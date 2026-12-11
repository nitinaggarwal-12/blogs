-- =============================================================================
-- Pattern A (Part 1): AlloyDB for PostgreSQL Row-Level Security (RLS) & RBAC
-- Enforces Hop 5 Data Isolation in Pattern A (Pooled Architecture)
--
-- IMPORTANT PostgreSQL RLS semantics:
-- A table with ENABLE ROW LEVEL SECURITY and ONLY an `AS RESTRICTIVE` policy
-- returns 0 rows for EVERY caller (PostgreSQL requires >= 1 PERMISSIVE policy
-- AND all RESTRICTIVE policies to pass). Each table below defines:
--   1) A PERMISSIVE tenant/role/agent base policy (`FOR ALL`), AND
--   2) `AS RESTRICTIVE` write/delete RBAC policies covering INSERT, UPDATE, and
--      DELETE (defense-in-depth alongside REVOKE/GRANT) so `read_only_analyst`
--      can never mutate or delete rows.
-- Note: PgBouncer (`pool_mode = transaction`) pools connections under one shared
-- non-bypass LOGIN role (`cymbal_mcp_app`, or an AlloyDB IAM DB user created via
-- `gcloud alloydb users create <sa> --type=IAM_BASED` granted `cymbal_mcp_app`).
-- =============================================================================

CREATE TABLE IF NOT EXISTS cymbal_incidents (
    incident_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    service_name VARCHAR(128) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    summary TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Non-superuser, non-bypass-RLS application LOGIN role used by PgBouncer / MCP servers
-- (For AlloyDB IAM Auth, create the SA user via `gcloud alloydb users create ... --type=IAM_BASED`.)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cymbal_mcp_app') THEN
        CREATE ROLE cymbal_mcp_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION;
    END IF;
END
$$;

REVOKE ALL ON TABLE cymbal_incidents FROM PUBLIC;
GRANT SELECT (incident_id, tenant_id, service_name, severity, summary, created_at)
    ON TABLE cymbal_incidents TO cymbal_mcp_app;
GRANT UPDATE (severity, summary)
    ON TABLE cymbal_incidents TO cymbal_mcp_app;

-- Enable and force Row-Level Security even for table owners
ALTER TABLE cymbal_incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE cymbal_incidents FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation_rls_policy ON cymbal_incidents;
DROP POLICY IF EXISTS tenant_incidents_write_rbac_policy ON cymbal_incidents;
DROP POLICY IF EXISTS tenant_incidents_delete_rbac_policy ON cymbal_incidents;

-- 1. PERMISSIVE base policy: fail-closed when any transaction-scoped claim is missing
CREATE POLICY tenant_isolation_rls_policy ON cymbal_incidents
    AS PERMISSIVE
    FOR ALL
    USING (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND NULLIF(current_setting('app.current_user_role', true), '') IS NOT NULL
        AND current_setting('app.current_user_role', true) IN (
            'sre_admin',
            'compliance_officer',
            'read_only_analyst'
        )
        AND NULLIF(current_setting('app.current_agent_id', true), '') IS NOT NULL
        AND current_setting('app.current_agent_id', true) IN (
            'cymbal_shared_diagnostic_agent',
            'cymbal_regulatory_compliance_agent'
        )
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND current_setting('app.current_user_role', true) = 'sre_admin'
        AND current_setting('app.current_agent_id', true) = 'cymbal_shared_diagnostic_agent'
    );

-- 3. RESTRICTIVE DELETE RBAC policy: defense-in-depth blocking read_only_analyst DELETE
CREATE POLICY tenant_incidents_delete_rbac_policy ON cymbal_incidents
    AS RESTRICTIVE
    FOR DELETE
    USING (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND current_setting('app.current_user_role', true) = 'sre_admin'
        AND current_setting('app.current_agent_id', true) = 'cymbal_shared_diagnostic_agent'
    );

-- 2. RESTRICTIVE write RBAC policy: only sre_admin + shared diagnostic agent may UPDATE
CREATE POLICY tenant_incidents_write_rbac_policy ON cymbal_incidents
    AS RESTRICTIVE
    FOR UPDATE
    USING (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND current_setting('app.current_user_role', true) = 'sre_admin'
        AND current_setting('app.current_agent_id', true) = 'cymbal_shared_diagnostic_agent'
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND current_setting('app.current_user_role', true) = 'sre_admin'
        AND current_setting('app.current_agent_id', true) = 'cymbal_shared_diagnostic_agent'
    );

-- 3. RESTRICTIVE DELETE RBAC policy: defense-in-depth blocking read_only_analyst DELETE
CREATE POLICY tenant_incidents_delete_rbac_policy ON cymbal_incidents
    AS RESTRICTIVE
    FOR DELETE
    USING (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND current_setting('app.current_user_role', true) = 'sre_admin'
        AND current_setting('app.current_agent_id', true) = 'cymbal_shared_diagnostic_agent'
    );

-- Episodic vector memory table (pgvector 768d) governed by identical FORCE RLS invariant
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS agent_episodic_memory (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(768),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

REVOKE ALL ON TABLE agent_episodic_memory FROM PUBLIC;
GRANT SELECT (id, tenant_id, content, embedding, created_at)
    ON TABLE agent_episodic_memory TO cymbal_mcp_app;
GRANT INSERT (id, tenant_id, content, embedding)
    ON TABLE agent_episodic_memory TO cymbal_mcp_app;
GRANT UPDATE (content, embedding)
    ON TABLE agent_episodic_memory TO cymbal_mcp_app;

ALTER TABLE agent_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_episodic_memory FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation_policy ON agent_episodic_memory;
DROP POLICY IF EXISTS tenant_memory_insert_rbac_policy ON agent_episodic_memory;
DROP POLICY IF EXISTS tenant_memory_write_rbac_policy ON agent_episodic_memory;
DROP POLICY IF EXISTS tenant_memory_delete_rbac_policy ON agent_episodic_memory;

-- 1. PERMISSIVE base policy
CREATE POLICY tenant_isolation_policy ON agent_episodic_memory
    AS PERMISSIVE
    FOR ALL
    USING (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND NULLIF(current_setting('app.current_user_role', true), '') IS NOT NULL
        AND current_setting('app.current_user_role', true) IN (
            'sre_admin',
            'compliance_officer',
            'read_only_analyst'
        )
        AND NULLIF(current_setting('app.current_agent_id', true), '') IS NOT NULL
        AND current_setting('app.current_agent_id', true) IN (
            'cymbal_shared_diagnostic_agent',
            'cymbal_regulatory_compliance_agent'
        )
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant', true)
        AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
        AND current_setting('app.current_agent_id', true) IN (
            'cymbal_shared_diagnostic_agent',
            'cymbal_regulatory_compliance_agent'
        )
    );

-- 2. RESTRICTIVE write RBAC policies: block read_only_analyst INSERT and UPDATE mutations
CREATE POLICY tenant_memory_insert_rbac_policy ON agent_episodic_memory
    AS RESTRICTIVE
    FOR INSERT
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
    );

-- 3. RESTRICTIVE DELETE RBAC policy: defense-in-depth blocking read_only_analyst DELETE
CREATE POLICY tenant_memory_delete_rbac_policy ON agent_episodic_memory
    AS RESTRICTIVE
    FOR DELETE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
    );

CREATE POLICY tenant_memory_write_rbac_policy ON agent_episodic_memory
    AS RESTRICTIVE
    FOR UPDATE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
    );

-- 3. RESTRICTIVE DELETE RBAC policy: defense-in-depth blocking read_only_analyst DELETE
CREATE POLICY tenant_memory_delete_rbac_policy ON agent_episodic_memory
    AS RESTRICTIVE
    FOR DELETE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
        AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
    );

-- Seed canonical FinVault Bank and RetailStream Corp incidents
INSERT INTO cymbal_incidents (incident_id, tenant_id, service_name, severity, summary)
VALUES
    ('INC-FV-9001', 'finvault', 'Core-Ledger-Wire-Settlement', 'P1',
     'Latency spike on wire settlement queue; trace contains ACCT-8849201944 and SWIFT-FNVTUS33XXX.'),
    ('INC-RS-4012', 'retailstream', 'Checkout-Payment-Gateway', 'P1',
     'Timeout in payment capture; raw log includes card 4532-9910-8821-7743.')
ON CONFLICT (incident_id) DO NOTHING;
