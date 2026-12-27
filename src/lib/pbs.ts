import type { CollectionEntry } from 'astro:content';

type Race = CollectionEntry<'races'>;

export const STANDARD_DISTANCES = [
	['5km', 5],
	['10km', 10],
	['21.1km', 21.1],
	['42.2km', 42.2],
	['50km', 50],
	['100km', 100],
] as const;

export const raceDate = (r: Race) => r.data.raceDate ?? r.data.pubDate;

export const seconds = (t: string) => t.split(':').reduce((acc, n) => acc * 60 + Number(n), 0);

/** Running distance of a race in km, or undefined for multisport/unknown races. */
export function runDistance(r: Race): number | undefined {
	const { parts, distanceKm, title } = r.data;
	if (parts.some((p) => p.discipline && p.discipline !== 'run')) return undefined; // triathlon/duathlon
	if (distanceKm) return distanceKm;
	const km = title.match(/(\d+(?:\.\d+)?)\s*km\b/i);
	if (km) return Number(km[1]);
	if (/half/i.test(title)) return 21.1;
	if (/marathon/i.test(title)) return 42.2;
	const total = parts.reduce((s, p) => s + (p.distanceKm ?? 0), 0);
	return total || undefined;
}

/** Fastest completed race at each standard distance (within 2%), optionally since a date. */
export function personalBests(races: Race[], since?: Date) {
	const eligible = races.filter(
		(r) => r.data.status === 'Completed' && r.data.finishTime && (!since || raceDate(r) >= since),
	);
	return STANDARD_DISTANCES.flatMap(([label, km]) => {
		const best = eligible
			.filter((r) => {
				const d = runDistance(r);
				return d !== undefined && Math.abs(d - km) / km <= 0.02;
			})
			.sort((a, b) => seconds(a.data.finishTime!) - seconds(b.data.finishTime!))[0];
		return best ? [{ label, race: best }] : [];
	});
}
