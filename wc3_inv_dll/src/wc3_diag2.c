
/* wc3_diag v2 - read-only. Them: liet ke SECTION handle trong game (granted access, SEC_IMAGE/SEC_COMMIT,
   size, maximum protect suy luan), va doc PE FileAlignment/SectionAlignment + layout section tu file exe.
   Khong ghi gi vao game, khong attach. */
#include <windows.h>
#include <tlhelp32.h>
#include <psapi.h>
#include <stdio.h>
#include <stdint.h>

static FILE *out;
#define P(...) do{ printf(__VA_ARGS__); if(out) fprintf(out,__VA_ARGS__);}while(0)
static const char* prot_s(DWORD p){switch(p&0xFF){case PAGE_NOACCESS:return"NOACCESS";case PAGE_READONLY:return"R--";case PAGE_READWRITE:return"RW-";case PAGE_WRITECOPY:return"WC-";case PAGE_EXECUTE:return"--X";case PAGE_EXECUTE_READ:return"R-X";case PAGE_EXECUTE_READWRITE:return"RWX";case PAGE_EXECUTE_WRITECOPY:return"WCX";default:return"?";}}
static const char* type_s(DWORD t){if(t==MEM_IMAGE)return"IMAGE";if(t==MEM_MAPPED)return"MAPPED";if(t==MEM_PRIVATE)return"PRIVATE";return"?";}

typedef DWORD (WINAPI *pGMFN)(HANDLE,LPVOID,LPWSTR,DWORD);
typedef BOOL (WINAPI *pIW2)(HANDLE,USHORT*,USHORT*);
typedef BOOL (WINAPI *pGPMP)(HANDLE,int,PVOID,SIZE_T);
typedef LONG (WINAPI *pRGV)(void*);
typedef LONG (NTAPI *pNQSI)(ULONG,PVOID,ULONG,PULONG);
typedef LONG (NTAPI *pNQS)(HANDLE,int,PVOID,SIZE_T,PSIZE_T);
typedef LONG (NTAPI *pNQO)(HANDLE,int,PVOID,ULONG,PULONG);

typedef struct { PVOID Object; ULONG_PTR UniqueProcessId; ULONG_PTR HandleValue; ULONG GrantedAccess; USHORT CreatorBackTraceIndex; USHORT ObjectTypeIndex; ULONG HandleAttributes; ULONG Reserved; } SYS_HANDLE_ENTRY;
typedef struct { ULONG_PTR NumberOfHandles; ULONG_PTR Reserved; SYS_HANDLE_ENTRY Handles[1]; } SYS_HANDLE_INFO_EX;
typedef struct { PVOID BaseAddress; ULONG AllocationAttributes; LARGE_INTEGER MaximumSize; } SECTION_BASIC_INFO;

static DWORD find_wc3(void){DWORD pid=0;HANDLE s=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);PROCESSENTRY32W pe;pe.dwSize=sizeof pe;if(Process32FirstW(s,&pe))do{if(lstrcmpiW(pe.szExeFile,L"Warcraft III.exe")==0){pid=pe.th32ProcessID;break;}}while(Process32NextW(s,&pe));CloseHandle(s);return pid;}

static USHORT g_section_type_index(pNQSI NQSI){
    /* tao 1 section cua chinh minh, tim trong bang handle de biet ObjectTypeIndex cua "Section" */
    HANDLE me=CreateFileMappingW(INVALID_HANDLE_VALUE,NULL,PAGE_READWRITE,0,0x1000,NULL);
    if(!me) return 0;
    USHORT idx=0; ULONG sz=1<<20; PVOID buf=NULL; LONG st;
    for(int tries=0;tries<8;tries++){ buf=realloc(buf,sz); ULONG need=0; st=NQSI(0x40,buf,sz,&need); if(st==0)break; sz*= 2; }
    if(st==0){ SYS_HANDLE_INFO_EX*hi=(SYS_HANDLE_INFO_EX*)buf; DWORD mypid=GetCurrentProcessId();
        for(ULONG_PTR i=0;i<hi->NumberOfHandles;i++){ if((DWORD)hi->Handles[i].UniqueProcessId==mypid && (HANDLE)hi->Handles[i].HandleValue==me){ idx=hi->Handles[i].ObjectTypeIndex; break; } } }
    free(buf); CloseHandle(me); return idx;
}

static void parse_pe(const wchar_t*path){
    HANDLE f=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,NULL,OPEN_EXISTING,0,NULL);
    if(f==INVALID_HANDLE_VALUE){ P("  (khong mo duoc file exe de doc PE, loi %lu)\n",GetLastError()); return; }
    static unsigned char d[0x1000]; DWORD rd=0; ReadFile(f,d,sizeof d,&rd,NULL);
    DWORD e=*(DWORD*)(d+0x3C); if(e+0x100>rd){CloseHandle(f);P("  (PE header ngoai 4K)\n");return;}
    unsigned short nsec=*(unsigned short*)(d+e+6), optsz=*(unsigned short*)(d+e+20-4+16);
    DWORD opt=e+24;
    DWORD SA=*(DWORD*)(d+opt+32), FA=*(DWORD*)(d+opt+36), SOI=*(DWORD*)(d+opt+56);
    unsigned short DllChar=*(unsigned short*)(d+opt+70);
    P("  SectionAlignment=0x%lX FileAlignment=0x%lX SizeOfImage=0x%lX DllChar=0x%04X\n",SA,FA,SOI,DllChar);
    P("  (FileAlignment<PAGE 0x1000 => %s; SectionAlignment=0x%lX)\n", FA<0x1000?"CO (sections chong trang tren dia)":"khong", SA);
    DWORD so=opt+optsz;
    for(int i=0;i<nsec && so+i*40+40<=rd;i++){ char nm[9]={0}; memcpy(nm,d+so+i*40,8); DWORD vsz=*(DWORD*)(d+so+i*40+8),va=*(DWORD*)(d+so+i*40+12),rawsz=*(DWORD*)(d+so+i*40+16),sc=*(DWORD*)(d+so+i*40+36);
        P("    %-8s va=%08lX vsz=%08lX raw=%08lX %c%c%c\n",nm,va,vsz,rawsz, sc&0x40000000?'R':'-', sc&0x80000000?'W':'-', sc&0x20000000?'X':'-'); }
    CloseHandle(f);
}

int main(void){
    out=fopen("wc3_diag2_report.txt","w");
    P("==== WC3 DIAG v2 (read-only) ====\n");
    HMODULE k32=GetModuleHandleW(L"kernel32.dll"),nt=GetModuleHandleW(L"ntdll.dll"),ps=LoadLibraryW(L"psapi.dll");
    pRGV RtlGetVersion=(pRGV)(void*)GetProcAddress(nt,"RtlGetVersion");
    if(RtlGetVersion){struct{DWORD sz,maj,min,bld,plat;wchar_t csd[128];DWORD a,b;WORD c,dd,ee,ff;}v;v.sz=sizeof v;RtlGetVersion(&v);P("OS: Windows %lu.%lu build %lu\n",v.maj,v.min,v.bld);}
    pNQSI NQSI=(pNQSI)(void*)GetProcAddress(nt,"NtQuerySystemInformation");
    pNQS NQS=(pNQS)(void*)GetProcAddress(nt,"NtQuerySection");
    pIW2 IW2=(pIW2)(void*)GetProcAddress(k32,"IsWow64Process2");

    DWORD pid=find_wc3();
    if(!pid){P("\n!! Khong thay 'Warcraft III.exe'. Mo game truoc roi chay lai.\n");if(out)fclose(out);printf("\n(Enter de thoat)\n");getchar();return 1;}
    P("\nWarcraft III.exe PID=%lu\n",pid);
    HANDLE h=OpenProcess(PROCESS_QUERY_INFORMATION|PROCESS_VM_READ|PROCESS_DUP_HANDLE,FALSE,pid);
    if(!h){ h=OpenProcess(PROCESS_QUERY_INFORMATION|PROCESS_VM_READ,FALSE,pid); P("(khong co PROCESS_DUP_HANDLE: %lu - van chay phan khac)\n",GetLastError()); }
    if(!h){P("OpenProcess loi %lu (thu Run as administrator)\n",GetLastError());if(out)fclose(out);getchar();return 1;}
    if(IW2){USHORT pm=0,nm=0;if(IW2(h,&pm,&nm))P("IsWow64Process2: proc=0x%04X native=0x%04X\n",pm,nm);}

    /* module exe + cac vung */
    HMODULE mods[1024];DWORD need=0; EnumProcessModulesEx(h,mods,sizeof mods,&need,0x03);
    HMODULE exe=mods[0]; MODULEINFO mi; GetModuleInformation(h,exe,&mi,sizeof mi);
    uintptr_t base=(uintptr_t)mi.lpBaseOfDll,end=base+mi.SizeOfImage;
    P("\n== VUNG BO NHO exe base=%08X SizeOfImage=%08X ==\n",(unsigned)base,(unsigned)mi.SizeOfImage);
    pGMFN GMFN=(pGMFN)(void*)GetProcAddress(k32,"K32GetMappedFileNameW"); if(!GMFN&&ps)GMFN=(pGMFN)(void*)GetProcAddress(ps,"GetMappedFileNameW");
    uintptr_t a=base; int anyimg=0;
    while(a<end){MEMORY_BASIC_INFORMATION m;if(!VirtualQueryEx(h,(void*)a,&m,sizeof m))break;wchar_t fn[MAX_PATH];fn[0]=0;if((m.Type==MEM_MAPPED||m.Type==MEM_IMAGE)&&GMFN)GMFN(h,(void*)a,fn,MAX_PATH);
        P("  %08X +%08X %-7s cur=%-3s max=%-3s %ls\n",(unsigned)(uintptr_t)m.BaseAddress,(unsigned)m.RegionSize,type_s(m.Type),prot_s(m.Protect),prot_s(m.AllocationProtect),fn);
        if(m.Type==MEM_IMAGE)anyimg=1; a=(uintptr_t)m.BaseAddress+m.RegionSize; if(!m.RegionSize)break;}
    P(anyimg?"  => CO MEM_IMAGE: mapping CHUAN, select-24 ghi .text duoc.\n":"  => KHONG co IMAGE (toan MAPPED): .text khong ghi duoc kieu thuong.\n");

    /* PE tren dia */
    wchar_t exepath[MAX_PATH]=L""; GetModuleFileNameExW(h,exe,exepath,MAX_PATH);
    P("\n== PE HEADER tren dia (%ls) ==\n",exepath); parse_pe(exepath);

    /* liet ke SECTION handle trong game */
    P("\n== SECTION handle trong tien trinh game ==\n");
    if(!NQSI||!NQS){ P("  (thieu NtQuerySystemInformation/NtQuerySection)\n"); }
    else {
        USHORT secidx=g_section_type_index(NQSI);
        P("  ObjectTypeIndex cua 'Section' = %u\n",secidx);
        ULONG sz=1<<21; PVOID buf=NULL; LONG st=-1;
        for(int t=0;t<9;t++){ buf=realloc(buf,sz); ULONG nd=0; st=NQSI(0x40,buf,sz,&nd); if(st==0)break; sz=nd? nd+0x10000 : sz*2; }
        if(st!=0){ P("  NtQuerySystemInformation(0x40) st=%08lX\n",(unsigned long)st); }
        else {
            SYS_HANDLE_INFO_EX*hi=(SYS_HANDLE_INFO_EX*)buf; int nsec=0,writable=0,bigmatch=0;
            for(ULONG_PTR i=0;i<hi->NumberOfHandles;i++){
                SYS_HANDLE_ENTRY*he=&hi->Handles[i];
                if((DWORD)he->UniqueProcessId!=pid) continue;
                if(secidx && he->ObjectTypeIndex!=secidx) continue;
                HANDLE dup=NULL;
                if(!DuplicateHandle(h,(HANDLE)he->HandleValue,GetCurrentProcess(),&dup,0,FALSE,DUPLICATE_SAME_ACCESS)) continue;
                SECTION_BASIC_INFO sbi; memset(&sbi,0,sizeof sbi); SIZE_T rl=0;
                if(NQS(dup,0,&sbi,sizeof sbi,&rl)==0){
                    nsec++;
                    unsigned long long msz=(unsigned long long)sbi.MaximumSize.QuadPart;
                    int img=(sbi.AllocationAttributes&0x1000000)!=0, commit=(sbi.AllocationAttributes&0x8000000)!=0;
                    int canW=(he->GrantedAccess&0x2 /*SECTION_MAP_WRITE*/)!=0;
                    if(canW)writable++;
                    if(msz==0x1AA0000ULL||msz==0x1F95000ULL){bigmatch++; P("   *** KHOP SIZE image/.text ***\n");}
                    P("   handle %04X acc=%08lX attr=%08lX%s%s size=0x%llX mapWrite=%s\n",
                        (unsigned)he->HandleValue,he->GrantedAccess,sbi.AllocationAttributes, img?" SEC_IMAGE":"", commit?" SEC_COMMIT":"", msz, canW?"YES":"no");
                }
                CloseHandle(dup);
            }
            P("  => Tong %d section handle cua game; %d co SECTION_MAP_WRITE; %d khop size image.\n",nsec,writable,bigmatch);
            if(bigmatch==0) P("  => KHONG tim thay section handle ung voi image => loader da DONG handle. Khong the alias-write.\n");
        }
        free(buf);
    }
    CloseHandle(h);
    P("\n==== XONG. Gui wc3_diag2_report.txt. ====\n");
    if(out)fclose(out); printf("\n(da luu wc3_diag2_report.txt. Enter de thoat)\n"); getchar(); return 0;
}
