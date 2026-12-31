/* wc3_dropscan.h - read war3map.j from a .w3x/.w3m MPQ (or the matching chapter inside a .w3n campaign)
   and parse per-object drop tables. Self-contained C (uses miniz for zlib). Read-only, no crashes. */
#ifndef WC3_DROPSCAN_H
#define WC3_DROPSCAN_H
#include <stddef.h>
#include <stdio.h>

typedef struct {
    char  src_type;        /* 'd' = destructable, 'u' = unit */
    char  src_raw[8];      /* source object rawcode, NUL-terminated (e.g. "LTbr") */
    float x, y;            /* source position */
    char  item_raw[8];     /* dropped item rawcode, NUL-terminated */
    int   chance_permille; /* drop chance for this entry, 0..1000 */
} ds_record;

/* random-access reader: read n bytes at absolute offset 'off' (base already added). 0 = ok */
typedef int (*ds_read_fn)(void *ctx, unsigned long long off, void *dst, unsigned n);
typedef struct { ds_read_fn read; void *ctx; unsigned long long base, size; } ds_reader;
typedef struct ds_mpq ds_mpq;

/* map fingerprint: initial playable area (= SetCameraBounds literals in main) + start location 0 */
typedef struct { int have_bounds, have_start; double minx, miny, maxx, maxy, sx, sy; } ds_fp;

ds_mpq *ds_mpq_open(const ds_reader *r);
int  ds_mpq_read(ds_mpq *m, const char *name, unsigned char **out, size_t *n);
int  ds_mpq_sub(ds_mpq *m, const char *name, ds_reader *sub);
void ds_mpq_close(ds_mpq *m);
int  ds_campaign_maps(ds_mpq *m, char (*names)[260], int max);

int  ds_fp_from_j(const char *j, size_t n, ds_fp *fp);
int  ds_fp_match(const ds_fp *map, const ds_fp *want);
int  ds_archive_read_j(const ds_reader *r, char **j, size_t *n, ds_fp *fp);
int  ds_campaign_pick_j(const ds_reader *r, const ds_fp *want, char **j, size_t *n,
                        char *chosen, int chosen_cap, int *nmaps, int *nmatch);

int  ds_parse_j(const char *j, size_t n, ds_record **out, int *count, int *out_fns, int *out_sources);
int  ds_extract_j_from_mpq(const unsigned char *buf, size_t len, char **out_j, size_t *out_n);
int  ds_reader_stdio(FILE *f, ds_reader *r);
int  ds_read_map_j(const char *mapfile, char **out_j, size_t *out_n);
void ds_free(void *p);
#endif
