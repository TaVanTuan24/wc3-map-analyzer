
/* wc3_diag.exe - CHAN DOAN read-only cho WC3 1.31 x86 (khong ghi gi vao game, khong co attach).
   Chay KHI game Warcraft III.exe dang chay. In ra wc3_diag_report.txt: vi sao .text la MEM_MAPPED,
   backing file cua .text, mitigation policy, module list, OS build, Dev Drive/OneDrive, SAC/HVCI. */
#include <windows.h>
#include <tlhelp32.h>
#include <psapi.h>
#include <stdio.h>
#include <stdint.h>

static FILE *out;
#define P(...) do{ printf(__VA_ARGS__); if(out) fprintf(out,__VA_ARGS__);}while(0)

static const char* prot_s(DWORD p){
    switch(p & 0xFF){
        case PAGE_NOACCESS: return "NOACCESS";
        case PAGE_READONLY: return "R--";
        case PAGE_READWRITE: return "RW-";
        case PAGE_WRITECOPY: return "WC-";
        case PAGE_EXECUTE: return "--X";
        case PAGE_EXECUTE_READ: return "R-X";
        case PAGE_EXECUTE_READWRITE: return "RWX";
        case PAGE_EXECUTE_WRITECOPY: return "WCX";
        default: return "?";
    }
}
static const char* type_s(DWORD t){
    if(t==MEM_IMAGE) return "IMAGE";
    if(t==MEM_MAPPED) return "MAPPED";
    if(t==MEM_PRIVATE) return "PRIVATE";
    return "?";
}

typedef DWORD (WINAPI *pK32GetMappedFileNameW)(HANDLE,LPVOID,LPWSTR,DWORD);
typedef BOOL (WINAPI *pIsWow64Process2)(HANDLE,USHORT*,USHORT*);
typedef BOOL (WINAPI *pGetProcessMitigationPolicy)(HANDLE,int,PVOID,SIZE_T);
typedef LONG (WINAPI *pRtlGetVersion)(void*);

static DWORD find_wc3(void){
    DWORD pid=0;
    HANDLE s=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    PROCESSENTRY32W pe; pe.dwSize=sizeof pe;
    if(Process32FirstW(s,&pe)) do{
        if(lstrcmpiW(pe.szExeFile,L"Warcraft III.exe")==0){ pid=pe.th32ProcessID; break; }
    }while(Process32NextW(s,&pe));
    CloseHandle(s);
    return pid;
}

static void regqd(const char*label, HKEY root, const wchar_t*sub, const wchar_t*val){
    DWORD data=0, cb=sizeof data, type=0;
    LONG r=RegGetValueW(root,sub,val,RRF_RT_REG_DWORD,&type,&data,&cb);
    if(r==ERROR_SUCCESS) P("  %s = %lu\n",label,data);
    else P("  %s = (khong doc duoc / khong ton tai, code %ld)\n",label,r);
}
static void regqs(const char*label, HKEY root, const wchar_t*sub, const wchar_t*val){
    wchar_t buf[512]; DWORD cb=sizeof buf, type=0;
    LONG r=RegGetValueW(root,sub,val,RRF_RT_REG_SZ,&type,buf,&cb);
    if(r==ERROR_SUCCESS) P("  %s = %ls\n",label,buf);
    else P("  %s = (none, code %ld)\n",label,r);
}

int main(void){
    out=fopen("wc3_diag_report.txt","w");
    P("==== WC3 DIAG (read-only) ====\n");
    HMODULE k32=GetModuleHandleW(L"kernel32.dll"), nt=GetModuleHandleW(L"ntdll.dll"), ps=LoadLibraryW(L"psapi.dll");
    pRtlGetVersion RtlGetVersion=(pRtlGetVersion)(void*)GetProcAddress(nt,"RtlGetVersion");
    if(RtlGetVersion){ struct{DWORD sz,maj,min,bld,plat;wchar_t csd[128];DWORD a,b;WORD c,d,e,f;}v; v.sz=sizeof v; RtlGetVersion(&v);
        P("OS: Windows %lu.%lu build %lu\n",v.maj,v.min,v.bld); }
    pIsWow64Process2 IsWow64Process2=(pIsWow64Process2)(void*)GetProcAddress(k32,"IsWow64Process2");

    DWORD pid=find_wc3();
    if(!pid){ P("\n!! Khong thay tien trinh 'Warcraft III.exe'. Hay MO GAME truoc (vao den man hinh chinh hoac vao tran) roi chay lai file nay.\n"); if(out)fclose(out); printf("\n(nhan Enter de thoat)\n"); getchar(); return 1; }
    P("\nWarcraft III.exe PID = %lu\n",pid);
    HANDLE h=OpenProcess(PROCESS_QUERY_INFORMATION|PROCESS_VM_READ,FALSE,pid);
    if(!h){ P("OpenProcess loi %lu (thu chay file nay voi quyen Administrator)\n",GetLastError()); if(out)fclose(out); getchar(); return 1; }

    if(IsWow64Process2){ USHORT pm=0,nm=0; if(IsWow64Process2(h,&pm,&nm)) P("IsWow64Process2: processMachine=0x%04X nativeMachine=0x%04X (0x8664=x64,0xAA64=ARM64,0x14C=x86)\n",pm,nm); }

    /* module list cua game */
    HMODULE mods[1024]; DWORD need=0;
    P("\n== MODULE trong game (base, path) ==\n");
    if(EnumProcessModulesEx(h,mods,sizeof mods,&need,0x03)){
        int nmod=need/sizeof(HMODULE);
        for(int i=0;i<nmod;i++){ wchar_t path[MAX_PATH]; if(GetModuleFileNameExW(h,mods[i],path,MAX_PATH)) P("  %08X  %ls\n",(unsigned)(uintptr_t)mods[i],path); }
    } else P("  EnumProcessModulesEx loi %lu\n",GetLastError());

    /* vung bo nho cua module exe chinh */
    HMODULE exe=mods[0];
    MODULEINFO mi; GetModuleInformation(h,exe,&mi,sizeof mi);
    uintptr_t base=(uintptr_t)mi.lpBaseOfDll, end=base+mi.SizeOfImage;
    P("\n== VUNG BO NHO cua Warcraft III.exe  base=%08X  SizeOfImage=%08X ==\n",(unsigned)base,(unsigned)mi.SizeOfImage);
    pK32GetMappedFileNameW GetMappedFileNameW_=(pK32GetMappedFileNameW)(void*)GetProcAddress(k32,"K32GetMappedFileNameW");
    if(!GetMappedFileNameW_ && ps) GetMappedFileNameW_=(pK32GetMappedFileNameW)(void*)GetProcAddress(ps,"GetMappedFileNameW");
    int sawImage=0, sawMapped=0;
    uintptr_t a=base;
    while(a<end){
        MEMORY_BASIC_INFORMATION m;
        if(!VirtualQueryEx(h,(void*)a,&m,sizeof m)) break;
        wchar_t fn[MAX_PATH]; fn[0]=0;
        if((m.Type==MEM_MAPPED||m.Type==MEM_IMAGE) && GetMappedFileNameW_) GetMappedFileNameW_(h,(void*)a,fn,MAX_PATH);
        P("  %08X +%08X  %-7s  cur=%-3s max=%-3s  %ls\n",
            (unsigned)(uintptr_t)m.BaseAddress,(unsigned)m.RegionSize,type_s(m.Type),prot_s(m.Protect),prot_s(m.AllocationProtect), fn);
        if(m.Type==MEM_IMAGE) sawImage=1;
        if(m.Type==MEM_MAPPED) sawMapped=1;
        a=(uintptr_t)m.BaseAddress+m.RegionSize;
        if(m.RegionSize==0) break;
    }
    P("\n== KET LUAN ve mapping ==\n");
    if(sawMapped && !sawImage) P("  .text/code cua game la MEM_MAPPED (KHONG phai IMAGE chuan). Day la ly do VirtualProtect ghi .text bi loi 87.\n  -> Xem cot cuoi: file nao dang 'backing' vung code (neu la \\Device...\\Warcraft III.exe => exe duoc map kieu file thuong; neu trong => section an danh/pagefile = process-hollow).\n");
    else if(sawImage) P("  Co vung MEM_IMAGE -> mapping CHUAN. Tren may nhu vay select-24 ghi .text duoc binh thuong.\n");

    /* mitigation policy cua game */
    pGetProcessMitigationPolicy GMP=(pGetProcessMitigationPolicy)(void*)GetProcAddress(k32,"GetProcessMitigationPolicy");
    P("\n== MITIGATION POLICY (game) ==\n");
    if(GMP){
        DWORD d;
        if(GMP(h,1,&d,4)) P("  DEP flags=0x%lX\n",d);            /* ProcessDEPPolicy */
        if(GMP(h,2,&d,4)) P("  ASLR flags=0x%lX\n",d);
        if(GMP(h,3,&d,4)) P("  DynamicCode(ACG) flags=0x%lX  (bit0 ProhibitDynamicCode=1 => chan code dong/RWX)\n",d);
        if(GMP(h,4,&d,4)) P("  StrictHandle flags=0x%lX\n",d);
        if(GMP(h,5,&d,4)) P("  SystemCallDisable flags=0x%lX\n",d);
        if(GMP(h,7,&d,4)) P("  ExtensionPoint flags=0x%lX\n",d);
        if(GMP(h,8,&d,4)) P("  ControlFlowGuard flags=0x%lX\n",d);
        if(GMP(h,9,&d,4)) P("  Signature(MicrosoftSignedOnly) flags=0x%lX\n",d);
        if(GMP(h,10,&d,4)) P("  FontDisable flags=0x%lX\n",d);
        if(GMP(h,11,&d,4)) P("  ImageLoad flags=0x%lX (NoRemoteImages/NoLowLabel/PreferSystem32)\n",d);
        if(GMP(h,13,&d,4)) P("  UserShadowStack(CET) flags=0x%lX\n",d);
        if(GMP(h,15,&d,4)) P("  RedirectionTrust flags=0x%lX\n",d);
    } else P("  GetProcessMitigationPolicy khong co.\n");

    /* duong dan + o dia cua exe */
    wchar_t exepath[MAX_PATH]=L""; GetModuleFileNameExW(h,exe,exepath,MAX_PATH);
    P("\n== DUONG DAN & O DIA ==\n  exe = %ls\n",exepath);
    if(exepath[1]==L':'){
        wchar_t root[4]={exepath[0],L':',L'\\',0};
        wchar_t fsname[64]=L"",volname[128]=L""; DWORD ser=0,mcl=0,flags=0;
        GetVolumeInformationW(root,volname,128,&ser,&mcl,&flags,fsname,64);
        UINT dt=GetDriveTypeW(root);
        P("  o dia %ls  filesystem=%ls  driveType=%u (3=FIXED)\n",root,fsname,dt);
        if(lstrcmpiW(fsname,L"ReFS")==0) P("  -> O ReFS: co the la Dev Drive. Dev Drive co the map file khac thuong.\n");
    }
    if(wcsstr(exepath,L"OneDrive")||wcsstr(exepath,L"\\Users\\")) P("  -> duong dan nam trong profile/OneDrive? kiem tra lai.\n");

    /* registry he thong (read-only) */
    P("\n== BAO VE HE THONG (registry, read-only) ==\n");
    regqd("Smart App Control (CI VerifiedAndReputablePolicyState: 0=off 1=on 2=eval)",HKEY_LOCAL_MACHINE,L"SYSTEM\\CurrentControlSet\\Control\\CI\\Policy",L"VerifiedAndReputablePolicyState");
    regqd("HVCI (DeviceGuard Scenarios HypervisorEnforcedCodeIntegrity Enabled)",HKEY_LOCAL_MACHINE,L"SYSTEM\\CurrentControlSet\\Control\\DeviceGuard\\Scenarios\\HypervisorEnforcedCodeIntegrity",L"Enabled");
    regqd("VBS (DeviceGuard EnableVirtualizationBasedSecurity)",HKEY_LOCAL_MACHINE,L"SYSTEM\\CurrentControlSet\\Control\\DeviceGuard",L"EnableVirtualizationBasedSecurity");
    P("\n  IFEO cho Warcraft III.exe (neu co Debugger/GlobalFlag => co launcher/can thiep):\n");
    regqs("  IFEO Debugger",HKEY_LOCAL_MACHINE,L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options\\Warcraft III.exe",L"Debugger");
    regqd("  IFEO GlobalFlag",HKEY_LOCAL_MACHINE,L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options\\Warcraft III.exe",L"GlobalFlag");

    CloseHandle(h);
    P("\n==== XONG. Gui file wc3_diag_report.txt cho nguoi ho tro. ====\n");
    if(out) fclose(out);
    printf("\n(da luu wc3_diag_report.txt. Nhan Enter de thoat)\n"); getchar();
    return 0;
}
