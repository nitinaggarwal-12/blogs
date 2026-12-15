-- =============================================================================
-- Pattern B: Sovereign Silo AlloyDB for PostgreSQL Intra-Tenant RLS & RBAC
-- Enforces Hop 5 Defense-in-Depth Isolation in Pattern B (Dedicated Silo)
--
-- Even inside a single-tenant Google Cloud project, intra-tenant least privilege
-- prevents `read_only_analyst` users or the shared SRE Diagnostic Agent from
-- reading, inserting, updating, or deleting restricted Regulatory Compliance Agent dockets.
--
-- PostgreSQL RLS invariant: every table with `ENABLE ROW LEVEL SECURITY` defines
--   1) A PERMISSIVE base policy (`FOR ALL`), AND
--   2) `AS RESTRICTIVE` RBAC policies covering INSERT, UPDATE, and DELETE
--      (defense-in-depth alongside REVOKE/GRANT),
-- because a table with ONLY `RESTRICTIVE` policies returns 0 rows for everyone.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS regulatory_examination_dockets (
    docket_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    regime VARCHAR(32) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    summary TEXT NOT NULL,
    cmek_key_version VARCHAR(256) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Non-superuser, non-bypass-RLS application LOGIN role used by Silo MCP servers
-- (For AlloyDB IAM Auth, create the SA user via `gcloud alloydb users create ... --type=IAM_BASED`.)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cymbal_silo_mcp_app') THEN
        CREATE ROLE cymbal_silo_mcp_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION;
    END IF;
END
$$;

REVOKE ALL ON TABLE regulatory_examination_dockets FROM PUBLIC;
GRANT SELECT (docket_id, tenant_id, regime, severity, summary, cmek_key_version, created_at)
    ON TABLE regulatory_examination_dockets TO cymbal_silo_mcp_app;
GRANT UPDATE (severity, summary)
    ON TABLE regulatory_examination_dockets TO cymbal_silo_mcp_app;

ALTER TABLE regulatory_examination_dockets ENABLE ROW LEVEL SECURITY;
ALTER TABLE regulatory_examination_dockets FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS silo_docket_base_rls_policy ON regulatory_examination_dockets;
DROP POLICY IF EXISTS silo_docket_insert_rbac_policy ON regulatory_examination_dockets;
DROP POLICY IF EXISTS silo_docket_write_rbac_policy ON regulatory_examination_dockets;
DROP POLICY IF EXISTS silo_docket_delete_rbac_policy ON regulatory_examination_dockets;

-- 1. PERMISSIVE base policy: locks reads & writes strictly to verified single-tenant + authorized roles/agent
CREATE POLICY silo_docket_base_rls_policy ON regulatory_examination_dockets
    AS PERMISSIVE
    FOR ALL
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
        AND current_setting('app.current_user_role', true) IN (
            'compliance_officer',
            'sre_admin',
            'read_only_analyst'
        )
        AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
        AND current_setting('app.current_user_role', true) = 'compliance_officer'
        AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
    );

-- 2. RESTRICTIVE write/delete RBAC policies: only compliance_officer + regulatory agent may INSERT/UPDATE/DELETE
CREATE POLICY silo_docket_insert_rbac_policy ON regulatory_examination_dockets
    AS RESTRICTIVE
    FOR INSERT
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND current_setting('app.current_user_role', true) = 'compliance_officer'
        AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
    );

CREATE POLICY silo_docket_write_rbac_policy ON regulatory_examination_dockets
    AS RESTRICTIVE
    FOR UPDATE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND current_setting('app.current_user_role', true) = 'compliance_officer'
        AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND current_setting('app.current_user_role', true) = 'compliance_officer'
        AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
    );

CREATE POLICY silo_docket_delete_rbac_policy ON regulatory_examination_dockets
    AS RESTRICTIVE
    FOR DELETE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND current_setting('app.current_user_role', true) = 'compliance_officer'
        AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
    );

-- Dedicated single-tenant episodic vector memory table (pgvector 768d)
CREATE TABLE IF NOT EXISTS silo_agent_episodic_memory (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    agent_id VARCHAR(96) NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(768),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

REVOKE ALL ON TABLE silo_agent_episodic_memory FROM PUBLIC;
GRANT SELECT (id, tenant_id, agent_id, content, embedding, created_at)
    ON TABLE silo_agent_episodic_memory TO cymbal_silo_mcp_app;
GRANT INSERT (id, tenant_id, agent_id, content, embedding)
    ON TABLE silo_agent_episodic_memory TO cymbal_silo_mcp_app;
GRANT UPDATE (content, embedding)
    ON TABLE silo_agent_episodic_memory TO cymbal_silo_mcp_app;

ALTER TABLE silo_agent_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE silo_agent_episodic_memory FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS silo_memory_base_rls_policy ON silo_agent_episodic_memory;
DROP POLICY IF EXISTS silo_memory_insert_rbac_policy ON silo_agent_episodic_memory;
DROP POLICY IF EXISTS silo_memory_write_rbac_policy ON silo_agent_episodic_memory;
DROP POLICY IF EXISTS silo_memory_delete_rbac_policy ON silo_agent_episodic_memory;

-- 1. PERMISSIVE base policy: prevents cross-agent memory reads & read_only_analyst writes inside the silo
CREATE POLICY silo_memory_base_rls_policy ON silo_agent_episodic_memory
    AS PERMISSIVE
    FOR ALL
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN (
            'compliance_officer',
            'sre_admin',
            'read_only_analyst'
        )
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

-- 2. RESTRICTIVE write/delete RBAC policies: block read_only_analyst INSERT, UPDATE, and DELETE
CREATE POLICY silo_memory_insert_rbac_policy ON silo_agent_episodic_memory
    AS RESTRICTIVE
    FOR INSERT
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

CREATE POLICY silo_memory_write_rbac_policy ON silo_agent_episodic_memory
    AS RESTRICTIVE
    FOR UPDATE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );

CREATE POLICY silo_memory_delete_rbac_policy ON silo_agent_episodic_memory
    AS RESTRICTIVE
    FOR DELETE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
        AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
        AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
    );
