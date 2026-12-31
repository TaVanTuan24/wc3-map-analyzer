/* wc3_dropscan.c - read war3map.j from a .w3x/.w3m MPQ, or from the matching chapter map inside a
   .w3n campaign MPQ, and parse per-object drop tables. Standard MPQ (StormLib) algorithm, zlib via miniz.
   v8.56: reader based (no whole-file load of a 100+ MB campaign), encrypted files (incl. FIX_KEY),
   "scripts\war3map.j", nested maps inside .w3n, map fingerprint (initial camera bounds + start location 0)
   so the scanner only uses the map that is really being played. Read-only; all failures return nonzero. */
#include "wc3_dropscan.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include "miniz.h"

typedef uint32_t u32; typedef uint16_t u16; typedef uint8_t u8; typedef unsigned long long u64;
static void scpy(char *d, const char *s, size_t n){ size_t i=0; if(!n) return; for(; s[i] && i<n-1; i++) d[i]=s[i]; d[i]=0; }

/* ---------- MPQ crypt table + hashing (StormLib) ---------- */
static u32 g_crypt[0x500];
static volatile int g_crypt_done = 0;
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
    u8 *b = (u8*)ptr; u32 seed = 0xEEEEEEEE, i, n = nbytes / 4;
    for (i = 0; i < n; i++){
        u32 ch, v = (u32)b[i*4] | ((u32)b[i*4+1]<<8) | ((u32)b[i*4+2]<<16) | ((u32)b[i*4+3]<<24);
        seed += g_crypt[0x400 + (key & 0xFF)];
        ch = v ^ (key + seed);
        key = ((~key << 0x15) + 0x11111111) | (key >> 0x0B);
        seed = ch + seed + (seed << 5) + 3;
        b[i*4] = (u8)ch; b[i*4+1] = (u8)(ch>>8); b[i*4+2] = (u8)(ch>>16); b[i*4+3] = (u8)(ch>>24);
    }
}
static u32 rd32(const u8 *p){ return (u32)p[0] | ((u32)p[1]<<8) | ((u32)p[2]<<16) | ((u32)p[3]<<24); }
static u16 rd16(const u8 *p){ return (u16)(p[0] | (p[1]<<8)); }

/* ---------- readers ---------- */
static int rd_at(const ds_reader *r, u64 off, void *dst, u32 n){
    if (!r || !r->read) return 1;
    if (off > r->size || (u64)n > r->size - off) return 1;
    return r->read(r->ctx, r->base + off, dst, n);
}
typedef struct { const u8 *buf; size_t len; } memctx;
static int mem_read(void *ctx, u64 off, void *dst, u32 n){
    memctx *m = (memctx*)ctx;
    if (off > m->len || (u64)n > m->len - off) return 1;
    memcpy(dst, m->buf + off, n); return 0;
}
static int file_read(void *ctx, u64 off, void *dst, u32 n){
    FILE *f = (FILE*)ctx;
    if (fseek(f, (long)off, SEEK_SET) != 0) return 1;
    return fread(dst, 1, n, f) == n ? 0 : 1;
}

#define MPQ_FLAG_EXISTS     0x80000000u
#define MPQ_FLAG_SECTORCRC  0x04000000u
#define MPQ_FLAG_SINGLEUNIT 0x01000000u
#define MPQ_FLAG_FIXKEY     0x00020000u
#define MPQ_FLAG_ENCRYPTED  0x00010000u
#define MPQ_FLAG_COMPRESS   0x00000200u
#define MPQ_FLAG_IMPLODE    0x00000100u
#define DS_MAX_FILE         0x0C000000u   /* 192 MB */

struct ds_mpq { ds_reader r; u64 hoff; u32 sector_size, n_hash, n_block; u8 *hashtab, *blocktab; };

ds_mpq *ds_mpq_open(const ds_reader *r){
    u8 chunk[4096]; u64 off, lim; ds_mpq *m; u8 hdr[32]; u64 hoff = (u64)-1;
    crypt_init();
    if (!r || r->size < 32) return NULL;
    lim = r->size < (u64)0x2000000 ? r->size : (u64)0x2000000;   /* header within the first 32 MB, 512-aligned */
    for (off = 0; off + 32 <= lim && hoff == (u64)-1; off += sizeof chunk){
        u32 n = (u32)((lim - off) < sizeof chunk ? (lim - off) : sizeof chunk), k;
        if (n < 32) break;
        if (rd_at(r, off, chunk, n)) break;
        for (k = 0; k + 32 <= n; k += 512)
            if (chunk[k]=='M' && chunk[k+1]=='P' && chunk[k+2]=='Q' && chunk[k+3]==0x1A){ hoff = off + k; break; }
    }
    if (hoff == (u64)-1) return NULL;
    if (rd_at(r, hoff, hdr, 32)) return NULL;
    m = (ds_mpq*)calloc(1, sizeof *m); if (!m) return NULL;
    m->r = *r; m->hoff = hoff;
    m->sector_size = 512u << (rd16(hdr+14) & 0x1F);
    if (m->sector_size < 512 || m->sector_size > 0x100000) m->sector_size = 4096;
    {
        u32 hpos = rd32(hdr+16), bpos = rd32(hdr+20), nh = rd32(hdr+24), nb = rd32(hdr+28);
        u64 avail;
        if (nh == 0 || nh > (1u<<20) || (nh & (nh-1)) != 0){ free(m); return NULL; }
        if ((u64)hpos + hoff + (u64)nh*16 > r->size){ free(m); return NULL; }
        if ((u64)bpos + hoff >= r->size){ free(m); return NULL; }
        avail = (r->size - hoff - bpos) / 16;           /* protected maps lie about the block count */
        if ((u64)nb > avail) nb = (u32)avail;
        if (nb == 0 || nb > (1u<<20)){ free(m); return NULL; }
        m->n_hash = nh; m->n_block = nb;
        m->hashtab = (u8*)malloc((size_t)nh*16); m->blocktab = (u8*)malloc((size_t)nb*16);
        if (!m->hashtab || !m->blocktab || rd_at(r, hoff + hpos, m->hashtab, nh*16) || rd_at(r, hoff + bpos, m->blocktab, nb*16)){
            free(m->hashtab); free(m->blocktab); free(m); return NULL; }
        decrypt_block(m->hashtab, nh*16, hash_string("(hash table)", 3));
        decrypt_block(m->blocktab, nb*16, hash_string("(block table)", 3));
    }
    return m;
}
void ds_mpq_close(ds_mpq *m){ if (!m) return; free(m->hashtab); free(m->blocktab); free(m); }

static int mpq_find(ds_mpq *m, const char *name, u32 *boff, u32 *csize, u32 *fsize, u32 *flags){
    u32 hA = hash_string(name, 1), hB = hash_string(name, 2), start = hash_string(name, 0) & (m->n_hash - 1), i;
    for (i = 0; i < m->n_hash; i++){
        const u8 *he = m->hashtab + (size_t)((start + i) & (m->n_hash - 1))*16;
        u32 blk = rd32(he+12);
        if (blk == 0xFFFFFFFFu) return 1;
        if (rd32(he) == hA && rd32(he+4) == hB && blk < m->n_block){
            const u8 *be = m->blocktab + (size_t)blk*16;
            *boff = rd32(be); *csize = rd32(be+4); *fsize = rd32(be+8); *flags = rd32(be+12);
            if (!(*flags & MPQ_FLAG_EXISTS)) continue;
            return 0;
        }
    }
    return 1;
}
static u32 file_key(const char *name, u32 boff, u32 fsize, u32 flags){
    const char *b = name, *p; u32 key;
    for (p = name; *p; p++) if (*p == '\\' || *p == '/') b = p + 1;
    key = hash_string(b, 3);
    if (flags & MPQ_FLAG_FIXKEY) key = (key + boff) ^ fsize;
    return key;
}
static int sector_decompress(const u8 *in, u32 in_len, u8 *out, u32 want){
    mz_ulong dl = want;
    if (in_len == 0) return 1;
    if (in[0] != 0x02) return 2;                   /* only zlib (no bzip2 / pkware / huffman) */
    if (mz_uncompress(out, &dl, in + 1, in_len - 1) != MZ_OK) return 3;
    return dl == want ? 0 : 4;
}
int ds_mpq_read(ds_mpq *m, const char *name, unsigned char **out, size_t *outn){
    u32 boff, csize, fsize, flags, key = 0; u8 *res, *tmp = NULL; u64 base;
    *out = NULL; *outn = 0;
    if (!m || mpq_find(m, name, &boff, &csize, &fsize, &flags)) return 5;
    if (fsize == 0 || fsize > DS_MAX_FILE || csize > DS_MAX_FILE + 0x100000) return 6;
    if (flags & MPQ_FLAG_IMPLODE) return 7;
    base = m->hoff + boff;
    if (flags & MPQ_FLAG_ENCRYPTED) key = file_key(name, boff, fsize, flags);
    res = (u8*)malloc((size_t)fsize + 1); if (!res) return 9;
    if (flags & MPQ_FLAG_SINGLEUNIT){
        tmp = (u8*)malloc(csize ? csize : 1); if (!tmp){ free(res); return 9; }
        if (rd_at(&m->r, base, tmp, csize)){ free(tmp); free(res); return 8; }
        if (flags & MPQ_FLAG_ENCRYPTED) decrypt_block(tmp, csize, key);
        if ((flags & MPQ_FLAG_COMPRESS) && csize < fsize){ if (sector_decompress(tmp, csize, res, fsize)){ free(tmp); free(res); return 11; } }
        else { if (csize < fsize){ free(tmp); free(res); return 10; } memcpy(res, tmp, fsize); }
        free(tmp);
    } else {
        u32 ns = (fsize + m->sector_size - 1) / m->sector_size, s;
        if (!(flags & MPQ_FLAG_COMPRESS)){
            for (s = 0; s < ns; s++){
                u32 want = (s == ns-1) ? (fsize - s*m->sector_size) : m->sector_size;
                if (rd_at(&m->r, base + (u64)s*m->sector_size, res + (size_t)s*m->sector_size, want)){ free(res); return 8; }
                if (flags & MPQ_FLAG_ENCRYPTED) decrypt_block(res + (size_t)s*m->sector_size, want, key + s);
            }
        } else {
            u32 nt = ns + 1 + ((flags & MPQ_FLAG_SECTORCRC) ? 1 : 0); u8 *st = (u8*)malloc((size_t)nt*4);
            tmp = (u8*)malloc(m->sector_size + 64);
            if (!st || !tmp){ free(st); free(tmp); free(res); return 9; }
            if (rd_at(&m->r, base, st, nt*4)){ free(st); free(tmp); free(res); return 12; }
            if (flags & MPQ_FLAG_ENCRYPTED) decrypt_block(st, nt*4, key - 1);
            for (s = 0; s < ns; s++){
                u32 so = rd32(st + (size_t)s*4), se = rd32(st + (size_t)(s+1)*4), len;
                u32 want = (s == ns-1) ? (fsize - s*m->sector_size) : m->sector_size;
                if (se <= so || se - so > m->sector_size + 64){ free(st); free(tmp); free(res); return 13; }
                len = se - so;
                if (rd_at(&m->r, base + so, tmp, len)){ free(st); free(tmp); free(res); return 8; }
                if (flags & MPQ_FLAG_ENCRYPTED) decrypt_block(tmp, len, key + s);
                if (len < want){ if (sector_decompress(tmp, len, res + (size_t)s*m->sector_size, want)){ free(st); free(tmp); free(res); return 15; } }
                else memcpy(res + (size_t)s*m->sector_size, tmp, want);
            }
            free(st); free(tmp);
        }
    }
    res[fsize] = 0; *out = res; *outn = fsize; return 0;
}
/* raw stored file (no compression / encryption) -> window into the parent reader, no copy */
int ds_mpq_sub(ds_mpq *m, const char *name, ds_reader *sub){
    u32 boff, csize, fsize, flags;
    if (!m || mpq_find(m, name, &boff, &csize, &fsize, &flags)) return 5;
    if (flags & (MPQ_FLAG_COMPRESS|MPQ_FLAG_IMPLODE|MPQ_FLAG_ENCRYPTED)) return 6;
    if (csize < fsize || m->hoff + boff + (u64)fsize > m->r.size) return 7;
    *sub = m->r; sub->base = m->r.base + m->hoff + boff; sub->size = fsize; return 0;
}

/* ---------- map script + fingerprint ---------- */
static int read_j(ds_mpq *m, char **j, size_t *n){
    int rc = ds_mpq_read(m, "war3map.j", (unsigned char**)j, n);
    if (rc) rc = ds_mpq_read(m, "scripts\\war3map.j", (unsigned char**)j, n);
    return rc;
}
static const char *mfind(const char *p, const char *end, const char *needle){
    size_t nl = strlen(needle);
    if (nl == 0 || p > end || (size_t)(end-p) < nl) return NULL;
    for (; p + nl <= end; p++){ if (p[0]==needle[0] && memcmp(p, needle, nl)==0) return p; }
    return NULL;
}
/* numbers = leading literal of each top-level argument of the first call to fn */
static int call_args(const char *from, const char *end, const char *fn, double *v, int want){
    const char *p = mfind(from, end, fn), *a; int k = 0, depth = 0;
    if (!p) return 0;
    a = p + strlen(fn);
    while (a < end && *a != '(' && *a != '\n') a++;
    if (a >= end || *a != '(') return 0;
    a++;
    while (k < want && a < end && *a != '\n'){
        char tmp[48]; int t = 0; const char *q = a;
        while (q < end && (*q==' '||*q=='\t')) q++;
        while (q < end && t < 47 && ((*q>='0'&&*q<='9')||*q=='-'||*q=='.'||*q=='+'||*q=='e'||*q=='E')) tmp[t++] = *q++;
        tmp[t] = 0; if (t == 0) return k;
        v[k++] = atof(tmp);
        depth = 0;
        while (a < end && *a != '\n'){ if (*a=='(') depth++; else if (*a==')'){ if (depth==0) break; depth--; } else if (*a==',' && depth==0) break; a++; }
        if (a >= end || *a != ',') break;
        a++;
    }
    return k;
}
int ds_fp_from_j(const char *j, size_t n, ds_fp *fp){
    const char *end = j + n, *mn, *cf; double v[8];
    memset(fp, 0, sizeof *fp);
    mn = mfind(j, end, "function main takes nothing returns nothing");
    /* v8.56: SetCameraBounds nhan 4 cap goc (x1,y1..x4,y4) theo thu tu bat ky -> lay min/max cua ca 4 goc */
    if (mn){
        double v8[8]; int k = call_args(mn, end, "SetCameraBounds", v8, 8);
        if (k == 8){ int q; fp->minx=fp->maxx=v8[0]; fp->miny=fp->maxy=v8[1];
            for (q = 2; q < 8; q += 2){ if (v8[q] < fp->minx) fp->minx=v8[q]; if (v8[q] > fp->maxx) fp->maxx=v8[q]; if (v8[q+1] < fp->miny) fp->miny=v8[q+1]; if (v8[q+1] > fp->maxy) fp->maxy=v8[q+1]; }
            fp->have_bounds=1; }
        else if (call_args(mn, end, "SetCameraBounds", v, 4) == 4){ fp->minx=v[0]; fp->miny=v[1]; fp->maxx=v[2]; fp->maxy=v[3]; fp->have_bounds=1; }
    }
    cf = mfind(j, end, "function config takes nothing returns nothing");
    if (cf){
        const char *d = mfind(cf, end, "DefineStartLocation");
        while (d){
            double w[3];
            if (call_args(d, end, "DefineStartLocation", w, 3) == 3 && w[0] == 0.0){ fp->sx=w[1]; fp->sy=w[2]; fp->have_start=1; break; }
            d = mfind(d + 19, end, "DefineStartLocation");
            { const char *ef = mfind(cf, end, "\nendfunction"); if (ef && d && d > ef) break; }
        }
    }
    return fp->have_bounds ? 0 : 1;
}
/* 0 = no match, 1 = bounds match, 2 = bounds + start location match */
int ds_fp_match(const ds_fp *map, const ds_fp *want){
    const double tol = 4.0;
    if (!map->have_bounds || !want->have_bounds) return 0;
    if (fabs(map->minx-want->minx) > tol || fabs(map->miny-want->miny) > tol || fabs(map->maxx-want->maxx) > tol || fabs(map->maxy-want->maxy) > tol) return 0;
    if (map->have_start && want->have_start){
        if (fabs(map->sx-want->sx) > tol || fabs(map->sy-want->sy) > tol) return 0;
        return 2;
    }
    return 1;
}

static int ends_map(const char *s, size_t n){
    return n > 4 && s[n-4]=='.' && (s[n-3]=='w'||s[n-3]=='W') && s[n-2]=='3' && (s[n-1]=='x'||s[n-1]=='X'||s[n-1]=='m'||s[n-1]=='M');
}
static int add_name(char (*names)[260], int cnt, int max, const char *s, size_t n){
    int k;
    if (n == 0 || n >= 260 || cnt >= max) return cnt;
    for (k = 0; k < cnt; k++) if (strlen(names[k]) == n && memcmp(names[k], s, n) == 0) return cnt;
    memcpy(names[cnt], s, n); names[cnt][n] = 0; return cnt + 1;
}
/* chapter map names: (listfile) lines + strings ending .w3x/.w3m in war3campaign.w3f */
int ds_campaign_maps(ds_mpq *m, char (*names)[260], int max){
    unsigned char *b; size_t n, i, s; int cnt = 0;
    if (ds_mpq_read(m, "(listfile)", &b, &n) == 0){
        for (s = 0, i = 0; i <= n; i++){
            if (i == n || b[i]=='\r' || b[i]=='\n' || b[i]==';'){
                if (ends_map((const char*)b + s, i - s)) cnt = add_name(names, cnt, max, (const char*)b + s, i - s);
                s = i + 1;
            }
        }
        free(b);
    }
    if (ds_mpq_read(m, "war3campaign.w3f", &b, &n) == 0){
        for (s = 0, i = 0; i <= n; i++){
            if (i == n || b[i] == 0 || b[i] < 0x20){
                if (ends_map((const char*)b + s, i - s)) cnt = add_name(names, cnt, max, (const char*)b + s, i - s);
                s = i + 1;
            }
        }
        free(b);
    }
    return cnt;
}

/* war3map.j of one map archive given by a reader */
int ds_archive_read_j(const ds_reader *r, char **j, size_t *n, ds_fp *fp){
    ds_mpq *m = ds_mpq_open(r); int rc;
    *j = NULL; *n = 0;
    if (!m) return 2;
    rc = read_j(m, j, n);
    ds_mpq_close(m);
    if (rc) return 20 + rc;
    if (fp) ds_fp_from_j(*j, *n, fp);
    return 0;
}
static int chapter_j(ds_mpq *camp, const char *name, char **j, size_t *n, ds_fp *fp){
    ds_reader sub; int rc;
    if (ds_mpq_sub(camp, name, &sub) == 0) return ds_archive_read_j(&sub, j, n, fp);
    {
        unsigned char *buf; size_t blen; memctx mc; ds_reader mr;
        rc = ds_mpq_read(camp, name, &buf, &blen); if (rc) return 40 + rc;
        mc.buf = buf; mc.len = blen; mr.read = mem_read; mr.ctx = &mc; mr.base = 0; mr.size = blen;
        rc = ds_archive_read_j(&mr, j, n, fp);
        free(buf); return rc;
    }
}
/* Campaign (.w3n): pick the chapter whose fingerprint matches 'want'.
   Returns 0 + *j on success; 60 = no chapters, 61 = no match, 62 = ambiguous (different scripts match). */
static int same_records(const char *j1, size_t n1, const char *j2, size_t n2){
    ds_record *r1 = NULL, *r2 = NULL; int c1 = 0, c2 = 0, f, s, same;
    if (ds_parse_j(j1, n1, &r1, &c1, &f, &s) || ds_parse_j(j2, n2, &r2, &c2, &f, &s)){ ds_free(r1); ds_free(r2); return 0; }
    same = (c1 == c2) && (c1 == 0 || memcmp(r1, r2, (size_t)c1 * sizeof(ds_record)) == 0);
    ds_free(r1); ds_free(r2); return same;
}
int ds_campaign_pick_j(const ds_reader *r, const ds_fp *want, char **j, size_t *n,
                       char *chosen, int chosen_cap, int *nmaps, int *nmatch){
    ds_mpq *camp = ds_mpq_open(r); char (*names)[260]; int cnt, k, best = 0, nbest = 0, bi = -1;
    char *bj = NULL; size_t bn = 0; int ambiguous = 0;
    *j = NULL; *n = 0; if (nmaps) *nmaps = 0; if (nmatch) *nmatch = 0; if (chosen && chosen_cap) chosen[0] = 0;
    if (!camp) return 2;
    names = (char (*)[260])calloc(128, 260);
    if (!names){ ds_mpq_close(camp); return 9; }
    cnt = ds_campaign_maps(camp, names, 128);
    if (nmaps) *nmaps = cnt;
    if (cnt == 0){ free(names); ds_mpq_close(camp); return 60; }
    for (k = 0; k < cnt; k++){
        char *cj = NULL; size_t cn = 0; ds_fp fp; int sc;
        if (chapter_j(camp, names[k], &cj, &cn, &fp)) continue;
        sc = ds_fp_match(&fp, want);
        if (sc > best){ free(bj); bj = cj; bn = cn; best = sc; nbest = 1; bi = k; ambiguous = 0; continue; }
        if (sc > 0 && sc == best){
            nbest++;
            /* two chapters with the same fingerprint: fine only if they give the same drop list */
            if (!(cn == bn && memcmp(cj, bj, cn) == 0) && !same_records(cj, cn, bj, bn)) ambiguous = 1;
        }
        free(cj);
    }
    if (nmatch) *nmatch = nbest;
    if (bi >= 0 && chosen) scpy(chosen, names[bi], (size_t)chosen_cap);
    free(names); ds_mpq_close(camp);
    if (best == 0){ free(bj); return 61; }
    if (ambiguous){ free(bj); return 62; }
    *j = bj; *n = bn; return 0;
}

/* ---------- compatibility helpers (test tool / v8.53 API) ---------- */
int ds_extract_j_from_mpq(const unsigned char *buf, size_t flen, char **out_j, size_t *out_n){
    memctx mc; ds_reader r; mc.buf = buf; mc.len = flen;
    r.read = mem_read; r.ctx = &mc; r.base = 0; r.size = flen;
    return ds_archive_read_j(&r, out_j, out_n, NULL);
}
int ds_reader_stdio(FILE *f, ds_reader *r){
    long sz;
    if (!f || fseek(f, 0, SEEK_END) != 0) return 1;
    sz = ftell(f); if (sz <= 0) return 1;
    r->read = file_read; r->ctx = f; r->base = 0; r->size = (u64)sz; return 0;
}
int ds_read_map_j(const char *mapfile, char **out_j, size_t *out_n){
    FILE *f = fopen(mapfile, "rb"); ds_reader r; int rc;
    *out_j = NULL; *out_n = 0;
    if (!f) return 1;
    if (ds_reader_stdio(f, &r)){ fclose(f); return 1; }
    rc = ds_archive_read_j(&r, out_j, out_n, NULL);
    fclose(f); return rc;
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
