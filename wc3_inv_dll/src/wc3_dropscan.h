/* wc3_dropscan.h - read war3map.j from a .w3x MPQ and parse per-object drop tables.
   Self-contained C (uses miniz for zlib). Read-only, no crashes: all failures -> return nonzero / empty. */
#ifndef WC3_DROPSCAN_H
#define WC3_DROPSCAN_H
#include <stddef.h>

typedef struct {
    char  src_type;        /* 'd' = destructable, 'u' = unit */
    char  src_raw[8];      /* source object rawcode, NUL-terminated (e.g. "LTbr") */
    float x, y;            /* source position */
    char  item_raw[8];     /* dropped item rawcode, NUL-terminated */
    int   chance_permille; /* drop chance for this entry, 0..1000 (weight/group_total*1000) */
} ds_record;

/* Parse an in-memory war3map.j text. Caller owns *out (free with ds_free).
   Returns 0 on success. On success *count = number of exact-item records,
   *out_fns = # drop functions, *out_sources = # death-drop sources (dest+unit). */
int  ds_parse_j(const char *j, size_t n, ds_record **out, int *count,
                int *out_fns, int *out_sources);

/* Read + decompress "war3map.j" from a .w3x/.w3m MPQ on disk. Caller frees *out_j.
   Returns 0 on success, nonzero on any error (not an MPQ, no war3map.j, bad data). */
int  ds_extract_j_from_mpq(const unsigned char *buf, size_t len, char **out_j, size_t *out_n);
int  ds_read_map_j(const char *mapfile, char **out_j, size_t *out_n);

void ds_free(void *p);

#endif
