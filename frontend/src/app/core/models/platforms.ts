import { Platform } from './api.models';

export interface PlatformMeta {
  id: Platform;
  label: string;
  monogram: string;
  /** Tailwind classes for the monogram badge (brand-adjacent colours, no trademarked logos). */
  badge: string;
  /** What the official API requires before an integration can be enabled. */
  requirement: string;
}

export const PLATFORMS: PlatformMeta[] = [
  { id: 'youtube', label: 'YouTube', monogram: 'YT', badge: 'bg-red-100 text-red-700', requirement: 'Google OAuth consent screen verification' },
  { id: 'linkedin', label: 'LinkedIn', monogram: 'in', badge: 'bg-sky-100 text-sky-800', requirement: 'LinkedIn partner program approval' },
  { id: 'instagram', label: 'Instagram', monogram: 'IG', badge: 'bg-pink-100 text-pink-700', requirement: 'Meta App Review' },
  { id: 'facebook', label: 'Facebook', monogram: 'f', badge: 'bg-blue-100 text-blue-700', requirement: 'Meta App Review' },
  { id: 'threads', label: 'Threads', monogram: '@', badge: 'bg-slate-200 text-slate-800', requirement: 'Meta Threads API access' },
  { id: 'tiktok', label: 'TikTok', monogram: 'TT', badge: 'bg-zinc-200 text-zinc-800', requirement: 'TikTok Login Kit approval' },
  { id: 'x', label: 'X / Twitter', monogram: 'X', badge: 'bg-neutral-200 text-neutral-900', requirement: 'Paid X API tier' },
  { id: 'reddit', label: 'Reddit', monogram: 'r/', badge: 'bg-orange-100 text-orange-700', requirement: 'Reddit API registration' },
  { id: 'pinterest', label: 'Pinterest', monogram: 'P', badge: 'bg-rose-100 text-rose-700', requirement: 'Pinterest app approval' },
];

export const PLATFORM_BY_ID: Record<Platform, PlatformMeta> = Object.fromEntries(
  PLATFORMS.map((p) => [p.id, p]),
) as Record<Platform, PlatformMeta>;
