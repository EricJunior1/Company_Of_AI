// Server only. Reads and saves a company's agent settings, always as that company's tenant.
import { asTenant } from "@/modules/db/tenant";
import { AGENTS, type AgentId } from "@/modules/office/agents";
import type { AgentSettings } from "./options";

/** Only the agents that have a row: the user changed them, or they had work. */
export function loadAgents(tenantId: string) {
  return asTenant(tenantId, async (db) => {
    const { rows } = await db.query<
      AgentSettings & { id: AgentId; revoked: boolean }
    >(
      `SELECT slug AS id, name, voice_id AS voice,
              role_config->>'model' AS model, role_config->>'instructions' AS instructions,
              revoked_at IS NOT NULL AS revoked
         FROM agents WHERE slug IS NOT NULL`,
    );
    return rows;
  });
}

export function saveAgent(tenantId: string, id: AgentId, s: AgentSettings) {
  const role = AGENTS.find((a) => a.id === id)?.job; // fixed by the character, never by the user
  return asTenant(tenantId, (db) =>
    db.query(
      `INSERT INTO agents (tenant_id, slug, name, role, voice_provider, voice_id, role_config)
       VALUES ($1, $2, $3, $4, 'sarvam', $5, $6)
       ON CONFLICT (tenant_id, slug) DO UPDATE
         SET name = EXCLUDED.name, voice_provider = EXCLUDED.voice_provider,
             voice_id = EXCLUDED.voice_id, role_config = agents.role_config || EXCLUDED.role_config`,
      [
        tenantId,
        id,
        s.name,
        role,
        s.voice,
        { model: s.model, instructions: s.instructions },
      ],
    ),
  );
}

/** Switches one agent off or on again. The database stops its open work too (db/0012_versions_and_revoke.sql). */
export function revokeAgent(tenantId: string, id: AgentId, revoked: boolean) {
  const look = AGENTS.find((a) => a.id === id);
  return asTenant(tenantId, (db) =>
    db.query(
      `INSERT INTO agents (tenant_id, slug, name, role, revoked_at)
       VALUES ($1, $2, $3, $4, CASE WHEN $5 THEN now() END)
       ON CONFLICT (tenant_id, slug) DO UPDATE
         SET revoked_at = CASE WHEN $5 THEN coalesce(agents.revoked_at, now()) END`,
      [tenantId, id, look?.name, look?.job, revoked],
    ),
  );
}
