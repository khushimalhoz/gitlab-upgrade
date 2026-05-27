PRECHECKS = {

    "gitlab_version":
        "sudo gitlab-rake gitlab:env:info | grep Version",

    "database_size":
        "sudo gitlab-psql -c "
        "\"SELECT pg_size_pretty("
        "pg_database_size('gitlabhq_production')) "
        "AS db_size;\"",

    "background_migrations":
        "sudo gitlab-psql -c "
        "\"SELECT COUNT(*) "
        "FROM batched_background_migrations "
        "WHERE status NOT IN (3,6);\"",

    "disk_space":
        "df -h",

    "gitlab_health":
        "sudo gitlab-rake gitlab:check SANITIZE=true"
}

# ============================================================
# DATABASE ROW COUNT QUERY
# ============================================================

TABLE_ROW_COUNT_QUERY = """
SELECT c.relname, c.reltuples::bigint
FROM pg_class c
JOIN pg_namespace n
ON n.oid = c.relnamespace
WHERE n.nspname='public'
AND c.relname IN (
    'users',
    'projects',
    'issues',
    'merge_requests',
    'ci_pipelines',
    'ci_builds'
);
"""

# ============================================================
# DATABASE TABLE SIZE QUERY
# ============================================================

TABLE_SIZE_QUERY = """
SELECT relname,
       pg_size_pretty(
           pg_total_relation_size(relid)
       )
FROM pg_catalog.pg_statio_user_tables
WHERE relname IN (
    'users',
    'projects',
    'issues',
    'merge_requests',
    'ci_pipelines',
    'ci_builds'
)
ORDER BY pg_total_relation_size(relid) DESC;
"""