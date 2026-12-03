-- =============================================================================
-- Workstream 4.3: Hybrid Bridge AlloyDB for PostgreSQL Intra-Tenant RLS & RBAC
-- Enforces Hop 5 Defense-in-Depth Isolation in Pattern C (Dedicated PSC Spoke)
--
-- Even inside a single-tenant Enterprise PSC Spoke database, intra-tenant least
-- privilege prevents `read_only_analyst` users or unauthorized catalog agents
-- from mutating or inserting records owned by restricted domain agents.
--
-- PostgreSQL RLS invariant: every table with `ENABLE ROW LEVEL SECURITY` defines
--   1) A PERMISSIVE base policy (`FOR ALL`), AND
--   2) `AS RESTRICTIVE` write-RBAC policies covering EVERY granted write command
--      (`FOR UPDATE` and, where INSERT is granted, `FOR INSERT`),
-- because a table with ONLY `RESTRICTIVE` policies returns 0 rows for everyone.
-- =============================================================================

CREATE TABLE IF NOT EXISTS hybrid_spoke_telemetry (
    record_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    service_name VARCHAR(96) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    summary TEXT NOT NULL,
    cmek_key_version VARCHAR(256) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Non-superuser, non-bypass-RLS application role used by Spoke MCP servers
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cymbal_hybrid_mcp_app') THEN
        CREATE ROLE cymbal_hybrid_mcp_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION;
    END IF;
END
$$;

REVOKE ALL ON TABLE hybrid_spoke_telemetry FROM PUBLIC;
GRANT SELECT (record_id, tenant_id, service_name, severity, summary, cmek_key_version, created_at)
    ON TABLE hybrid_spoke_telemetry TO cymbal_hybrid_mcp_app;
GRANT UPDATE (severity, summary)
    ON TABLE hybrid_spoke_telemetry TO cymbal_hybrid_mcp_app;

ALTER TABLE hybrid_spoke_telemetry ENABLE ROW LEVEL SECURITY;
ALTER TABLE hybrid_spoke_telemetry FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS spoke_telemetry_base_rls_policy ON hybrid_spoke_telemetry;
DROP POLICY IF EXISTS spoke_telemetry_update_rbac_policy ON hybrid_spoke_telemetry;

-- 1. PERMISSIVE base policy: locks reads to verified tenant + entitled roles/agents
CREATE POLICY spoke_telemetry_base_rls_policy ON hybrid_spoke_telemetry
    AS PERMISSIVE
    FOR ALL
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN (
            'compliance_officer',
            'sre_admin',
            'read_only_analyst'
        )
        AND current_setting('app.current_agent_id', true) IN (
            'cymbal_shared_diagnostic_agent',
            'finvault_regulatory_compliance_agent'
        )
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

-- 2. RESTRICTIVE UPDATE RBAC policy: blocks read_only_analyst mutations
CREATE POLICY spoke_telemetry_update_rbac_policy ON hybrid_spoke_telemetry
    AS RESTRICTIVE
    FOR UPDATE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

-- Dedicated single-tenant episodic vector memory table inside the PSC Spoke
CREATE TABLE IF NOT EXISTS hybrid_spoke_episodic_memory (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    agent_id VARCHAR(96) NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(768),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

REVOKE ALL ON TABLE hybrid_spoke_episodic_memory FROM PUBLIC;
GRANT SELECT (id, tenant_id, agent_id, content, embedding, created_at)
    ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;
GRANT INSERT (id, tenant_id, agent_id, content, embedding)
    ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;
GRANT UPDATE (content, embedding)
    ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;

ALTER TABLE hybrid_spoke_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE hybrid_spoke_episodic_memory FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS spoke_memory_base_rls_policy ON hybrid_spoke_episodic_memory;
DROP POLICY IF EXISTS spoke_memory_insert_rbac_policy ON hybrid_spoke_episodic_memory;
DROP POLICY IF EXISTS spoke_memory_update_rbac_policy ON hybrid_spoke_episodic_memory;

-- 1. PERMISSIVE base policy: prevents cross-agent memory reads inside the spoke
CREATE POLICY spoke_memory_base_rls_policy ON hybrid_spoke_episodic_memory
    AS PERMISSIVE
    FOR ALL
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN (
            'compliance_officer',
            'sre_admin',
            'read_only_analyst'
        )
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

-- 2. RESTRICTIVE INSERT RBAC policy: blocks read_only_analyst memory inserts
CREATE POLICY spoke_memory_insert_rbac_policy ON hybrid_spoke_episodic_memory
    AS RESTRICTIVE
    FOR INSERT
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

-- 3. RESTRICTIVE UPDATE RBAC policy: blocks read_only_analyst memory updates
CREATE POLICY spoke_memory_update_rbac_policy ON hybrid_spoke_episodic_memory
    AS RESTRICTIVE
    FOR UPDATE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );
