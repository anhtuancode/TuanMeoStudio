/* TuanMeoStudio Shared Contract Types (Zero React Dependency) */

export type SkillCategory = "all" | "shorts" | "long" | "2d" | "3d" | "history";

export type SkillStatus = "builtin" | "pro" | "coming_soon";

export interface SkillCatalogItem {
  id: string;
  name: string;
  shortName: string;
  format: string;
  durationLabel: string;
  description: string;
  thumbStudio: string;
  thumbWebsite: string;
  ownedBuiltin: boolean;
  status: SkillStatus;
  badge?: string;
  hardwareLabel: string;
  hardwareKind: "cpu" | "gpu";
  categories: Exclude<SkillCategory, "all">[];
  steps: string[];
  costNote: string;
  studioRoute: string;
  libraryRoute: string;
}

export interface SkillsCatalogFile {
  version: number;
  skills: SkillCatalogItem[];
}

export interface StudioHealthPayload {
  ok: boolean;
  app?: "tuanmeostudio";
  version: string;
  render_concurrency: number;
  cafe_3d: boolean;
  stage3d: boolean;
  survival: boolean;
}

export interface LicenseLeasePayload {
  sub: string;
  device_id: string;
  tier: "free" | "creator" | "studio";
  owned_skills: string[];
  iat: number;
  exp: number;
}

export const STUDIO_LOCAL_PORTS = [8000, 18765] as const;
