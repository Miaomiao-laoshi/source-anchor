import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const PROVIDER_NAME = "source-anchor";
const SKILL_NAME = "source-anchor";
// Rank between user-agents (500) and BUNDLED_SKILL_RANK (600) so local overrides win cleanly.
const PLUGIN_SKILL_RANK = 550;

const SKILL_FILE_URL = new URL("../skills/source-anchor/SKILL.md", import.meta.url);
const RESOURCE_BASE = {
  kind: "directory",
  path: fileURLToPath(new URL("../skills/source-anchor/", import.meta.url)),
};

const FALLBACK_DESCRIPTION =
  "Anchor user-submitted inputs as the immutable core topic, strictly separate user facts from AI hypotheses and unverified or synthetic web content, and prevent long-conversation drift or error accumulation.";

/**
 * Extract frontmatter summary fields and body from SKILL.md without external YAML deps.
 * @param {string} raw
 * @returns {{ description: string, whenToUse?: string, body: string }}
 */
export function parseSkillMarkdown(raw) {
  const normalized = raw.replace(/\r\n/g, "\n");
  if (!normalized.startsWith("---\n")) {
    return { description: FALLBACK_DESCRIPTION, body: normalized.trim() };
  }
  const endMarker = normalized.indexOf("\n---\n", 4);
  if (endMarker === -1) {
    return { description: FALLBACK_DESCRIPTION, body: normalized.trim() };
  }
  const frontmatter = normalized.slice(4, endMarker);
  const body = normalized.slice(endMarker + 5).trim();
  const fields = parseSimpleYamlFields(frontmatter);
  return {
    description: fields.description || FALLBACK_DESCRIPTION,
    ...(fields.whenToUse ? { whenToUse: fields.whenToUse } : {}),
    body,
  };
}

function parseSimpleYamlFields(frontmatter) {
  const result = {};
  const lines = frontmatter.split("\n");
  let currentKey = null;
  let blockLines = [];

  const flushBlock = () => {
    if (currentKey !== null) {
      result[currentKey] = blockLines.join(" ").trim();
      currentKey = null;
      blockLines = [];
    }
  };

  for (const line of lines) {
    const foldedMatch = line.match(/^([a-zA-Z0-9_-]+):\s*[>-]-?\s*$/);
    if (foldedMatch) {
      flushBlock();
      currentKey = foldedMatch[1];
      continue;
    }
    const inlineMatch = line.match(/^([a-zA-Z0-9_-]+):\s*(.+)$/);
    if (inlineMatch && !line.startsWith(" ") && !line.startsWith("\t")) {
      flushBlock();
      const rawVal = inlineMatch[2].trim();
      result[inlineMatch[1]] = rawVal.replace(/^["']|["']$/g, "");
      continue;
    }
    if (currentKey !== null) {
      if (line.startsWith("  ") || line.startsWith("\t") || line.trim() === "") {
        if (line.trim()) blockLines.push(line.trim());
      } else {
        flushBlock();
      }
    }
  }
  flushBlock();
  return result;
}

const INVOCATION = {
  modelInvocable: true,
  userInvocable: true,
};

async function loadSkillDefinition() {
  const raw = await readFile(SKILL_FILE_URL, "utf8");
  const parsed = parseSkillMarkdown(raw);
  return {
    name: SKILL_NAME,
    description: parsed.description,
    ...(parsed.whenToUse ? { whenToUse: parsed.whenToUse } : {}),
    invocation: INVOCATION,
    provider: PROVIDER_NAME,
    source: "bundled",
    resourceBase: RESOURCE_BASE,
    path: fileURLToPath(SKILL_FILE_URL),
    content: parsed.body,
  };
}

const provider = {
  name: PROVIDER_NAME,
  async list() {
    const def = await loadSkillDefinition();
    return [
      {
        name: def.name,
        description: def.description,
        ...(def.whenToUse ? { whenToUse: def.whenToUse } : {}),
        invocation: INVOCATION,
        provider: PROVIDER_NAME,
        source: "bundled",
        resourceBase: RESOURCE_BASE,
        rank: PLUGIN_SKILL_RANK,
        locator: SKILL_FILE_URL,
        path: def.path,
      },
    ];
  },
  async get() {
    return loadSkillDefinition();
  },
};

/** Cordis plugin name for DeepSeek Harness (DSH). */
export const name = "source-anchor";

/** Required DSH skill registry service. */
export const inject = ["skills"];

/** Register the `source-anchor` skill provider on `ctx.skills`. */
export function apply(ctx) {
  ctx.skills.registerProvider(() => provider);
}
