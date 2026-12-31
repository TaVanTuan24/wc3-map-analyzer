/* wc3_dropscan.c - read war3map.j from a .w3x MPQ (zlib via miniz) and parse per-object drop tables.
   Standard MPQ (StormLib) algorithm. Read-only; all failures return nonzero / empty, never crash. */
#include "wc3_dropscan.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "miniz.h"

typedef uint32_t u32; typedef uint16_t u16; typedef uint8_t u8;
static void scpy(char *d, const char *s, size_t n){ size_t i=0; if(!n) return; for(; s[i] && i<n-1; i++) d[i]=s[i]; d[i]=0; }

/* ---------- MPQ crypt table + hashing (StormLib) ---------- */
static u32 g_crypt[0x500];
static int g_crypt_done = 0;
static void crypt_init(void){
    u32 seed = 0x00100001, i, j, k;
    if (g_crypt_done) return;
    for (i = 0; i < 0x100; i++){
        for (j = i, k = 0; k < 5; k++, j += 0x100){
            u32 t1, t2;
            seed = (seed * 125 + 3) % 0x2AAAAB; t1 = (seed & 0xFFFF) << 0x10;
            seed = (seed * 125 + 3) % 0x2AAAAB; t2 = (seed & 0xFFFF);
            g_crypt[j] = t1 | t2;
        }
    }
    g_crypt_done = 1;
}
static u32 hash_string(const char *s, u32 hash_type){
    u32 seed1 = 0x7FED7FED, seed2 = 0xEEEEEEEE; const unsigned char *p = (const unsigned char*)s;
    while (*p){
        u32 ch = *p++;
        if (ch >= 'a' && ch <= 'z') ch -= 32;
        if (ch == '/') ch = '\\';
        seed1 = g_crypt[(hash_type << 8) + ch] ^ (seed1 + seed2);
        seed2 = ch + seed1 + seed2 + (seed2 << 5) + 3;
    }
    return seed1;
}
static void decrypt_block(void *ptr, u32 nbytes, u32 key){
    u32 *data = (u32*)ptr, seed = 0xEEEEEEEE, i, n = nbytes / 4;
    for (i = 0; i < n; i++){
        u32 ch;
        seed += g_crypt[0x400 + (key & 0xFF)];
        ch = data[i] ^ (key + seed);
        key = ((~key << 0x15) + 0x11111111) | (key >> 0x0B);
        seed = ch + seed + (seed << 5) + 3;
        data[i] = ch;
    }
}

/* ---------- file helpers ---------- */
static u8 *read_whole(const char *path, size_t *outlen){
    FILE *f = fopen(path, "rb"); u8 *buf; long sz;
    if (!f) return NULL;
    if (fseek(f, 0, SEEK_END) != 0){ fclose(f); return NULL; }
    sz = ftell(f); if (sz <= 0){ fclose(f); return NULL; }
    if (fseek(f, 0, SEEK_SET) != 0){ fclose(f); return NULL; }
    buf = (u8*)malloc((size_t)sz); if (!buf){ fclose(f); return NULL; }
    if (fread(buf, 1, (size_t)sz, f) != (size_t)sz){ free(buf); fclose(f); return NULL; }
    fclose(f); *outlen = (size_t)sz; return buf;
}
static u32 rd32(const u8 *p){ return (u32)p[0] | ((u32)p[1]<<8) | ((u32)p[2]<<16) | ((u32)p[3]<<24); }
static u16 rd16(const u8 *p){ return (u16)(p[0] | (p[1]<<8)); }

#define MPQ_FLAG_EXISTS     0x80000000u
#define MPQ_FLAG_ENCRYPTED  0x00010000u
#define MPQ_FLAG_SINGLEUNIT 0x01000000u
#define MPQ_FLAG_COMPRESS   0x00000200u
#define MPQ_FLAG_IMPLODE    0x00000100u

static int sector_decompress(const u8 *in, u32 in_len, u8 *out, u32 out_cap, u32 *out_len){
    u8 mask;
    if (in_len == 0) return 1;
    mask = in[0];
    if (mask & 0x02){
        mz_ulong dl = out_cap;
        if (mz_uncompress((unsigned char*)out, &dl, (const unsigned char*)in + 1, in_len - 1) != MZ_OK) return 1;
        *out_len = (u32)dl; return 0;
    }
    return 1;
}
static long find_mpq_header(const u8 *buf, size_t len){
    size_t off;
    for (off = 0; off + 32 <= len; off += 512){
        if (buf[off]=='M' && buf[off+1]=='P' && buf[off+2]=='Q' && buf[off+3]==0x1A)
            return (long)off;
    }
    return -1;
}

int ds_extract_j_from_mpq(const unsigned char *buf, size_t flen, char **out_j, size_t *out_n){
    long hoff; const u8 *hdr;
    u32 sector_shift, hash_off, block_off, n_hash, n_block, sector_size;
    u8 *hashtab, *blocktab; u32 i, start, found_block = 0xFFFFFFFFu;
    u32 boff, csize, fsize, flags, n_sectors, tbl_bytes; const u8 *sectab, *fdata; char *out; u32 produced = 0, s;
    u32 hA, hB, h0;
    *out_j = NULL; *out_n = 0;
    crypt_init();
    if (!buf || flen < 32) return 1;
    hoff = find_mpq_header(buf, flen); if (hoff < 0){ return 2; }
    hdr = buf + hoff;
    sector_shift = rd16(hdr+14);
    hash_off = rd32(hdr+16); block_off = rd32(hdr+20);
    n_hash = rd32(hdr+24); n_block = rd32(hdr+28);
    sector_size = 512u << sector_shift;
    if (n_hash == 0 || n_hash > (1u<<24) || n_block == 0 || n_block > (1u<<24)){ return 3; }
    if ((size_t)hoff + hash_off + (size_t)n_hash*16 > flen){ return 3; }
    if ((size_t)hoff + block_off + (size_t)n_block*16 > flen){ return 3; }
    hashtab = (u8*)malloc((size_t)n_hash*16); blocktab = (u8*)malloc((size_t)n_block*16);
    if (!hashtab || !blocktab){ free(hashtab); free(blocktab); return 4; }
    memcpy(hashtab, buf + hoff + hash_off, (size_t)n_hash*16);
    memcpy(blocktab, buf + hoff + block_off, (size_t)n_block*16);
    decrypt_block(hashtab, n_hash*16, hash_string("(hash table)", 3));
    decrypt_block(blocktab, n_block*16, hash_string("(block table)", 3));
    hA = hash_string("war3map.j", 1); hB = hash_string("war3map.j", 2); h0 = hash_string("war3map.j", 0);
    start = h0 & (n_hash - 1);
    for (i = 0; i < n_hash; i++){
        u32 idx = (start + i) & (n_hash - 1);
        const u8 *he = hashtab + (size_t)idx*16;
        u32 name1 = rd32(he), name2 = rd32(he+4), blk = rd32(he+12);
        if (name1 == hA && name2 == hB && blk < n_block){ found_block = blk; break; }
    }
    free(hashtab);
    if (found_block == 0xFFFFFFFFu){ free(blocktab); return 5; }
    {
        const u8 *be = blocktab + (size_t)found_block*16;
        boff = rd32(be); csize = rd32(be+4); fsize = rd32(be+8); flags = rd32(be+12);
    }
    free(blocktab);
    if (!(flags & MPQ_FLAG_EXISTS) || fsize == 0 || fsize > 0x08000000u){ return 6; }
    if (flags & (MPQ_FLAG_ENCRYPTED|MPQ_FLAG_IMPLODE)){ return 7; }
    if ((size_t)hoff + boff + csize > flen){ return 8; }
    fdata = buf + hoff + boff;
    out = (char*)malloc((size_t)fsize + 1); if (!out){ return 9; }
    if (!(flags & MPQ_FLAG_COMPRESS)){
        if (csize < fsize){ free(out); return 10; }
        memcpy(out, fdata, fsize); produced = fsize;
    } else if (flags & MPQ_FLAG_SINGLEUNIT){
        u32 ol = fsize;
        if (sector_decompress(fdata, csize, (u8*)out, fsize, &ol) != 0){ free(out); return 11; }
        produced = ol;
    } else {
        n_sectors = (fsize + sector_size - 1) / sector_size;
        tbl_bytes = (n_sectors + 1) * 4;
        if (tbl_bytes > csize){ free(out); return 12; }
        sectab = fdata;
        for (s = 0; s < n_sectors; s++){
            u32 so = rd32(sectab + (size_t)s*4), se = rd32(sectab + (size_t)(s+1)*4);
            u32 raw_len, want = (s == n_sectors-1) ? (fsize - s*sector_size) : sector_size;
            if (se <= so || se > csize){ free(out); return 13; }
            raw_len = se - so;
            if (produced + want > fsize){ free(out); return 14; }
            if (raw_len >= want){
                memcpy(out + produced, fdata + so, want); produced += want;
            } else {
                u32 ol = want;
                if (sector_decompress(fdata + so, raw_len, (u8*)out + produced, want, &ol) != 0){ free(out); return 15; }
                produced += ol;
            }
        }
    }
   
    if (produced != fsize){ free(out); return 16; }
    out[fsize] = 0;
    *out_j = out; *out_n = fsize;
    return 0;
}


int ds_read_map_j(const char *mapfile, char **out_j, size_t *out_n){
    size_t flen = 0; u8 *buf; int rc;
    *out_j = NULL; *out_n = 0;
    buf = read_whole(mapfile, &flen); if (!buf) return 1;
    rc = ds_extract_j_from_mpq(buf, flen, out_j, out_n);
    free(buf);
    return rc;
}

/* ---------- war3map.j drop-table parser ---------- */
typedef struct { char kind; char raw[8]; long weight; int group; } jitem; /* kind: E exact, R random, N nodrop */
typedef struct { char name[64]; jitem *items; int nitems, cap; } jfunc;
typedef struct { char var[64]; char type; char raw[8]; float x, y; } jsrc;

static int read_rawcode(const char **pp, const char *end, char out[8]){
    const char *p = *pp; int i = 0;
    if (p >= end || *p != '\'') return 0;
    p++;
    while (p < end && *p != '\'' && i < 7){ out[i++] = *p++; }
    if (p >= end || *p != '\'') return 0;
    out[i] = 0; p++; *pp = p; return 1;
}
static long read_num(const char **pp, const char *end){
    const char *p = *pp; long v = 0; int neg = 0, hex = 0;
    while (p < end && (*p==' '||*p=='\t')) p++;
    if (p < end && *p=='-'){ neg=1; p++; }
    if (p < end && *p=='$'){ hex=1; p++; }
    if (hex){ while (p<end){ char ch=*p; int d; if(ch>='0'&&ch<='9')d=ch-'0'; else if(ch>='a'&&ch<='f')d=ch-'a'+10; else if(ch>='A'&&ch<='F')d=ch-'A'+10; else break; v=v*16+d; p++; } }
    else { while (p<end && *p>='0' && *p<='9'){ v=v*10+(*p-'0'); p++; } }
    *pp = p; return neg ? -v : v;
}
static void func_add(jfunc *f, char kind, const char *raw, long w, int grp){
    if (f->nitems >= f->cap){ f->cap = f->cap ? f->cap*2 : 8; f->items = (jitem*)realloc(f->items, (size_t)f->cap*sizeof(jitem)); }
    f->items[f->nitems].kind = kind;
    f->items[f->nitems].raw[0]=0; if (raw) scpy(f->items[f->nitems].raw, raw, sizeof f->items[f->nitems].raw);
    f->items[f->nitems].weight = w; f->items[f->nitems].group = grp; f->nitems++;
}
static int is_word(char ch){ return (ch>='A'&&ch<='Z')||(ch>='a'&&ch<='z')||(ch>='0'&&ch<='9')||ch=='_'; }
static int read_word(const char **pp, const char *end, char *out, int cap){
    const char *v = *pp; int vi = 0;
    while (v<end && (*v==' '||*v=='\t')) v++;
    while (v<end && is_word(*v) && vi<cap-1) out[vi++]=*v++;
    out[vi]=0; *pp=v; return vi;
}
static const char *mem_find(const char *p, const char *end, const char *needle){
    size_t nl = strlen(needle);
    if (nl == 0 || (size_t)(end-p) < nl) return NULL;
    for (; p + nl <= end; p++){ if (p[0]==needle[0] && memcmp(p, needle, nl)==0) return p; }
    return NULL;
}

int ds_parse_j(const char *j, size_t n, ds_record **out, int *count, int *out_fns, int *out_sources){
    const char *end = j + n, *p;
    jfunc *fns = NULL; int nfns = 0, capfns = 0;
    ds_record *recs = NULL; int nrec = 0, caprec = 0;
    jsrc *vars = NULL; int nvars = 0, capvars = 0;
    int src_count = 0;
    *out = NULL; *count = 0; if(out_fns)*out_fns=0; if(out_sources)*out_sources=0;

    /* pass 1: functions "takes nothing returns nothing" with drop items */
    p = j;
    while ((p = mem_find(p, end, "function ")) != NULL){
        const char *np = p + 9; char name[64]; int ni = 0;
        const char *sig = " takes nothing returns nothing";
        const char *body, *bend; int grp = 0; jfunc f; int has_item = 0;
        while (np < end && is_word(*np) && ni<63) name[ni++]=*np++;
        name[ni]=0;
        if (np + (long)strlen(sig) > end || memcmp(np, sig, strlen(sig)) != 0){ p += 9; continue; }
        body = np + strlen(sig);
        bend = mem_find(body, end, "\nendfunction");
        if (!bend){ p += 9; continue; }
        memset(&f, 0, sizeof f); scpy(f.name, name, sizeof f.name);
        /* RandomDistReset / RandomDistAddItem in source order */
        {
            const char *q = body;
            while (q < bend){
                const char *rReset = mem_find(q, bend, "RandomDistReset(");
                const char *rAdd   = mem_find(q, bend, "RandomDistAddItem(");
                const char *first = NULL; int which = 0;
                if (rReset && (!rAdd || rReset < rAdd)){ first = rReset; which = 1; }
                else if (rAdd){ first = rAdd; which = 2; }
                if (!first) break;
                if (which == 1){ grp++; q = rReset + 16; }
                else {
                    const char *a = rAdd + 18; char raw[8]; char kind; long w;
                    while (a < bend && (*a==' '||*a=='\t')) a++;
                    if (a < bend && *a=='\''){ if(!read_rawcode(&a,bend,raw)){ q=rAdd+18; continue; } kind='E'; }
                    else if (a+18 <= bend && memcmp(a,"ChooseRandomItemEx",18)==0){ const char *cp=mem_find(a,bend,")"); if(!cp){ q=rAdd+18; continue; } a=cp+1; kind='R'; raw[0]=0; }
                    else if (a+2 <= bend && a[0]=='-'&&a[1]=='1'){ a+=2; kind='N'; raw[0]=0; }
                    else { q = rAdd + 18; continue; }
                    while (a < bend && (*a==' '||*a=='\t')) a++;
                    if (a < bend && *a==','){
                        a++;
                        while (a < bend && (*a==' '||*a=='\t')) a++;
                        /* v8.53: trong so viet dang ky tu JASS, vd 'd' (=100) */
                        if (a + 2 < bend && *a=='\'' && a[1] != '\'' && a[2]=='\''){ w = (unsigned char)a[1]; a += 3; }
                        else w = read_num(&a, bend);
                    } else w = 0;
                    func_add(&f, kind, raw, w, grp);
                    if (kind=='E'||kind=='R') has_item = 1;
                    q = a;
                }
            }
        }
        /* direct UnitDropItem* / CreateItem with explicit rawcode as arg1 or arg2 */
        {
            const char *keys[2] = {"UnitDropItem", "CreateItem"}; int ki;
            for (ki=0; ki<2; ki++){
                const char *q = body;
                while ((q = mem_find(q, bend, keys[ki])) != NULL){
                    const char *a = q + strlen(keys[ki]); char raw[8];
                    const char *op = a; while (op<bend && is_word(*op)) op++;           /* skip rest of ident (UnitDropItemPoint) */
                    while (op<bend && (*op==' '||*op=='\t')) op++;
                    if (op<bend && *op=='('){
                        const char *z = op+1; int commas = 0, ok = 0;
                        while (z < bend && *z != ')' && *z != '\n'){
                            if (*z==','){ if(++commas>1) break; }
                            else if (*z=='\''){ ok = (commas<=1); break; }
                            z++;
                        }
                        if (ok){ const char *zz = z; if (read_rawcode(&zz, bend, raw)){ func_add(&f, 'E', raw, -2, grp+1000); has_item = 1; } }
                    }
                    q = a;
                }
            }
        }
        if (has_item){
            if (nfns >= capfns){ capfns = capfns?capfns*2:32; fns = (jfunc*)realloc(fns, (size_t)capfns*sizeof(jfunc)); }
            fns[nfns++] = f;
        } else { free(f.items); }
        p = bend + 12;
    }

    /* pass 2: line scan, link create -> death event -> addaction(function) */
    {
        const char *line = j; int have_pending = 0; jsrc pending; memset(&pending,0,sizeof pending);
        while (line < end){
            const char *nl = memchr(line, '\n', (size_t)(end-line)); const char *le = nl ? nl : end;
            const char *sc = mem_find(line, le, "set ");
            const char *cdA = mem_find(line, le, "CreateDestructable");
            const char *cuA = mem_find(line, le, "CreateUnit(");
            if (sc && (cdA||cuA) && mem_find(line, le, "=")){
                char var[64]; const char *v = sc+4; char type; const char *args = NULL;
                read_word(&v, le, var, sizeof var);
                if (cdA && (!cuA || cdA<cuA)){ type='d'; args = mem_find(cdA, le, "("); }
                else if (cuA){ type='u'; args = mem_find(cuA, le, "("); }
                if (args){
                    const char *a = args+1; char raw[8]; float x=0, y=0;
                    if (type=='u'){ const char *cm=mem_find(a,le,","); if(cm) a=cm+1; }
                    while (a<le && (*a==' '||*a=='\t')) a++;
                    if (a<le && *a=='\'' && read_rawcode(&a,le,raw)){
                        const char *c1=mem_find(a,le,","); if(c1){ x=(float)atof(c1+1); const char *c2=mem_find(c1+1,le,","); if(c2) y=(float)atof(c2+1); }
                        { int idx=-1,k; for(k=0;k<nvars;k++) if(strcmp(vars[k].var,var)==0){ idx=k; break; }
                          if(idx<0){ if(nvars>=capvars){ capvars=capvars?capvars*2:64; vars=(jsrc*)realloc(vars,(size_t)capvars*sizeof(jsrc)); } idx=nvars++; }
                          memset(&vars[idx],0,sizeof(jsrc)); scpy(vars[idx].var,var,sizeof vars[idx].var); vars[idx].type=type; scpy(vars[idx].raw,raw,sizeof vars[idx].raw); vars[idx].x=x; vars[idx].y=y; }
                    }
                }
                line = le + (nl?1:0); continue;
            }
            {
                const char *de = mem_find(line, le, "TriggerRegisterDeathEvent(");
                const char *ue = mem_find(line, le, "TriggerRegisterUnitEvent(");
                char vbuf[64]; const char *src = NULL;
                if (de) src = de+26;
                else if (ue && mem_find(line,le,"EVENT_UNIT_DEATH")) src = ue+25;
                if (src){
                    const char *cm = mem_find(src, le, ","); const char *vp = cm?cm+1:src;
                    read_word(&vp, le, vbuf, sizeof vbuf);
                    if (vbuf[0]){ int k; have_pending=0; for(k=0;k<nvars;k++) if(strcmp(vars[k].var,vbuf)==0){ pending=vars[k]; have_pending=1; break; } }
                    line = le + (nl?1:0); continue;
                }
            }
            {
                const char *aa = mem_find(line, le, "TriggerAddAction(");
                if (aa && have_pending){
                    const char *fp = mem_find(aa, le, "function ");
                    if (fp){ const char *v=fp+9; char fname[64]; int k, fi=-1;
                        read_word(&v, le, fname, sizeof fname);
                        for(k=0;k<nfns;k++) if(strcmp(fns[k].name,fname)==0){ fi=k; break; }
                        if (fi>=0){
                            jfunc *f=&fns[fi]; int gi;
                            for(gi=0;gi<f->nitems;gi++){
                                jitem *it=&f->items[gi]; int kk, permille;
                                if (it->kind!='E') continue;
                                /* v8.53: chi giu mon roi chac chan 100%:
                                   - roi truc tiep (UnitDropItem/CreateItem, weight -2), hoac
                                   - nhom RandomDist chi co dung 1 muc, la mon nay, trong so > 0
                                     (khong co -1 "khong roi", khong co mon khac / ChooseRandomItemEx). */
                                if (it->weight==-2) permille=1000;
                                else {
                                    int ngrp=0;
                                    for(kk=0;kk<f->nitems;kk++) if(f->items[kk].group==it->group) ngrp++;
                                    if (ngrp==1 && it->weight>0) permille=1000;
                                    else continue;
                                }
                                if (nrec>=caprec){ caprec=caprec?caprec*2:256; recs=(ds_record*)realloc(recs,(size_t)caprec*sizeof(ds_record)); }
                                memset(&recs[nrec],0,sizeof(ds_record));
                                recs[nrec].src_type=pending.type; scpy(recs[nrec].src_raw,pending.raw,sizeof recs[nrec].src_raw);
                                recs[nrec].x=pending.x; recs[nrec].y=pending.y; scpy(recs[nrec].item_raw,it->raw,sizeof recs[nrec].item_raw);
                                recs[nrec].chance_permille=permille; nrec++;
                            }
                            src_count++; have_pending=0;
                        }
                    }
                }
            }
            line = le + (nl?1:0);
        }
    }

    { int k; for(k=0;k<nfns;k++) free(fns[k].items); free(fns); free(vars); }
    *out=recs; *count=nrec; if(out_fns)*out_fns=nfns; if(out_sources)*out_sources=src_count;
    return 0;
}

void ds_free(void *p){ free(p); }
