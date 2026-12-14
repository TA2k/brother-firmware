#include "policies.h"
#include "quality.h"

#define WORD(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define BYTE(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define STORAGE_FAILED 6u
#define DEFAULT_RULES (BH17_COUNT_BASED_LOW_MASK | (BH17_CONTINUE_EMPTY_MASK << 4))
typedef int (*take_fn)(unsigned, uint32_t, unsigned);
typedef int (*one_fn)(uint32_t);
typedef int (*open_fn)(const char *, unsigned);
typedef int (*io_fn)(int, void *, unsigned);
typedef int (*noarg_fn)(void);
typedef int (*commit_fn)(const char *);

struct rule_cache { uint32_t packed, revision, slot, loaded, status; };
struct record { uint32_t magic, revision, packed, checksum; };
struct setting_store {
    uint32_t address, magic, limit, defaults;
    const char *files[2];
};
static const struct setting_store ink_store = {
    BH17_POLICY_STATE, 0x31524349u, 255u, DEFAULT_RULES,
    {"A:\\inkrule0.dat", "A:\\inkrule1.dat"}
};
static const struct setting_store quality_store = {
    BH17_QUALITY_STATE, 0x31515049u, 1u, 0u,
    {"A:\\printq0.dat", "A:\\printq1.dat"}
};
_Static_assert(sizeof(struct rule_cache) == 20, "Policy cache must fit its startup reservation");
static volatile struct rule_cache *cache(const struct setting_store *store)
{
    return (volatile struct rule_cache *)(uintptr_t)store->address;
}

static void storage_failed(void)
{
    cache(&ink_store)->status = STORAGE_FAILED;
    cache(&quality_store)->status = STORAGE_FAILED;
}

static uint32_t checksum(const struct record *r)
{
    const uint8_t *bytes = (const uint8_t *)r;
    uint32_t crc = UINT32_MAX;
    unsigned i, j;
    for (i = 0; i < 12; ++i) {
        crc ^= bytes[i];
        for (j = 0; j < 8; ++j) crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

/* -1 is an I/O failure, 0 is absent, 1 is valid, 2 is damaged. */
static int read_record(const struct setting_store *store, unsigned slot, struct record *r)
{
    uint8_t extra;
    int count, tail, closed;
    int fd = ((open_fn)(uintptr_t)0x404feadb)(store->files[slot], 0);
    if (fd < 0) return ((noarg_fn)(uintptr_t)0x409ff777)() == 2 ? 0 : -1;
    count = ((io_fn)(uintptr_t)0x404ff0a3)(fd, r, sizeof *r);
    tail = count == sizeof *r ? ((io_fn)(uintptr_t)0x404ff0a3)(fd, &extra, 1) : 0;
    closed = ((one_fn)(uintptr_t)0x404fea71)((uint32_t)fd);
    if (count < 0 || tail < 0 || closed != 0) return -1;
    if (count != sizeof *r || tail != 0 || r->magic != store->magic ||
        !r->revision || r->packed > store->limit || r->checksum != checksum(r)) return 2;
    return 1;
}

static enum bh17_rules_result storage_lock(void)
{
    uint32_t state[3] = {0};
    uint32_t bus = WORD(0x4282f880), filesystem = WORD(0x4282f88c);
    if (bh17_rules_blocked()) return BH17_RULES_UNCERTAIN;
    if (!bus || !filesystem || WORD(0x4282f888) != 0 || BYTE(0x42832e41) != 0 ||
        !WORD(0x428546d4) ||
        ((int (*)(uint32_t *))(uintptr_t)0x40f8a9b4)(state) != 0 || (state[0] & ~8u))
        return BH17_RULES_UNAVAILABLE;
    if (((take_fn)(uintptr_t)0x40a9a28f)(filesystem, 0, 10) != 0) return BH17_RULES_BUSY;
    if (((take_fn)(uintptr_t)0x40a9a28f)(bus, 0, 10) == 0) return BH17_RULES_OK;
    if (((one_fn)(uintptr_t)0x40a9a31d)(filesystem) != 0) {
        storage_failed();
        return BH17_RULES_UNCERTAIN;
    }
    return BH17_RULES_BUSY;
}

static int storage_unlock(void)
{
    int bus = ((one_fn)(uintptr_t)0x40a9a31d)(WORD(0x4282f880));
    int filesystem = ((one_fn)(uintptr_t)0x40a9a31d)(WORD(0x4282f88c));
    if (bus != 0 || filesystem != 0) { storage_failed(); return 0; }
    return 1;
}

static int load_locked(const struct setting_store *store)
{
    volatile struct rule_cache *state = cache(store);
    struct record records[2];
    int a = read_record(store, 0, &records[0]);
    int b = read_record(store, 1, &records[1]);
    unsigned slot;
    if (a < 0 || b < 0) return 0;
    if (a == 1 && b == 1 && records[0].revision == records[1].revision &&
        records[0].packed != records[1].packed) return 0;
    slot = b == 1 && (a != 1 || records[1].revision > records[0].revision);
    state->packed = a == 1 || b == 1 ? records[slot].packed :
        (a == 0 && b == 0 ? store->defaults : 0);
    state->revision = a == 1 || b == 1 ? records[slot].revision : 0;
    state->slot = a == 1 || b == 1 ? slot : 1;
    state->status = a == 2 || b == 2 ? BH17_RULES_UNCERTAIN : BH17_RULES_OK;
    state->loaded = 1;
    return 1;
}

static struct bh17_rules settings_get(const struct setting_store *store)
{
    volatile struct rule_cache *state = cache(store);
    struct bh17_rules rules = {0, 0};
    if (!state->loaded && storage_lock() == BH17_RULES_OK) {
        if (!load_locked(store)) state->status = BH17_RULES_UNAVAILABLE;
        storage_unlock();
    }
    if (state->loaded) {
        rules.packed = state->packed;
        rules.revision = state->revision;
    }
    return rules;
}

unsigned bh17_rules_cached_packed(void)
{
    return cache(&ink_store)->loaded ? cache(&ink_store)->packed : 0;
}

static unsigned settings_status(const struct setting_store *store)
{
    if (bh17_rules_blocked()) return BH17_RULES_UNCERTAIN;
    return cache(store)->loaded ? cache(store)->status : BH17_RULES_UNAVAILABLE;
}

int bh17_rules_blocked(void)
{
    return cache(&ink_store)->status == STORAGE_FAILED || cache(&quality_store)->status == STORAGE_FAILED;
}

static enum bh17_rules_result settings_save(const struct setting_store *store,
    const struct bh17_rules *expected, unsigned mask, unsigned value)
{
    volatile struct rule_cache *state = cache(store);
    struct record next, check;
    enum bh17_rules_result result = BH17_RULES_BUSY;
    unsigned slot;
    int fd, count, closed, readback;
    if (expected->packed > store->limit || (mask & ~store->limit) || (value & ~mask))
        return BH17_RULES_INVALID;
    result = storage_lock();
    if (result != BH17_RULES_OK) return result;
    if ((!state->loaded || state->status == BH17_RULES_UNCERTAIN) && !load_locked(store)) {
        result = BH17_RULES_UNAVAILABLE; goto done;
    }
    if (state->packed != expected->packed || state->revision != expected->revision) {
        result = BH17_RULES_STALE; goto done;
    }
    next.packed = (state->packed & ~mask) | value;
    if (next.packed == state->packed && state->revision && state->status == BH17_RULES_OK) {
        result = BH17_RULES_OK; goto done;
    }
    if (state->revision == UINT32_MAX) { result = BH17_RULES_INVALID; goto done; }
    next.magic = store->magic;
    next.revision = state->revision + 1;
    next.checksum = checksum(&next);
    slot = state->slot ^ 1u;
    fd = ((open_fn)(uintptr_t)0x404feadb)(store->files[slot], 0x19);
    if (fd < 0) { result = BH17_RULES_UNAVAILABLE; goto done; }
    count = ((io_fn)(uintptr_t)0x404ff02d)(fd, &next, sizeof next);
    closed = ((one_fn)(uintptr_t)0x404fea71)((uint32_t)fd);
    result = BH17_RULES_UNCERTAIN;
    if (count != sizeof next || closed != 0) goto uncertain;
    readback = read_record(store, slot, &check);
    if (readback != 1 || check.revision != next.revision || check.packed != next.packed)
        goto uncertain;
    if (((commit_fn)(uintptr_t)0x40a00185)(store->files[slot]) != 0) goto uncertain;
    readback = read_record(store, slot, &check);
    if (readback != 1 || check.revision != next.revision || check.packed != next.packed)
        goto uncertain;
    state->packed = next.packed;
    state->revision = next.revision;
    state->slot = slot;
    state->status = BH17_RULES_OK;
    result = BH17_RULES_OK;
    goto done;
uncertain:
    storage_failed();
done:
    if (!storage_unlock()) result = BH17_RULES_UNCERTAIN;
    return result;
}

struct bh17_rules bh17_rules_get(void) { return settings_get(&ink_store); }
struct bh17_rules bh17_quality_get(void) { return settings_get(&quality_store); }
unsigned bh17_rules_status(void) { return settings_status(&ink_store); }
unsigned bh17_quality_status(void) { return settings_status(&quality_store); }

enum bh17_rules_result bh17_rules_save(const struct bh17_rule_request *request)
{
    if (!request || request->color > 3 || request->low > 1 || request->empty > 1)
        return BH17_RULES_INVALID;
    return settings_save(&ink_store, &request->expected, 17u << request->color,
        (request->low << request->color) | (request->empty << (request->color + 4)));
}

enum bh17_rules_result bh17_quality_save(const struct bh17_quality_request *request)
{
    if (!request || request->mode > 1) return BH17_RULES_INVALID;
    return settings_save(&quality_store, &request->expected, 1u, request->mode);
}

void bh17_counter_flags(uint8_t *out)
{
    struct bh17_rules rules = bh17_rules_get();
    unsigned flags;
    if (bh17_rules_blocked()) {
        out[2] = BYTE(0x4283597e) & 15u;
        out[3] = (BYTE(0x42835982) & 15u) & (uint8_t)~out[2];
        return;
    }
    flags = (unsigned)((noarg_fn)(uintptr_t)0x404d2f6d)();
    unsigned empty = (flags & 15u) & ~(rules.packed >> 4);
    out[2] = (uint8_t)empty;
    out[3] = (uint8_t)((flags >> 4) & ~empty);
}
