#!/usr/bin/env node
// Create a skeleton blog post or race.
//
//   pnpm new post "My race report" [--tags running,trail] [--date 2026-01-31]
//   pnpm new race "Brisbane Marathon" --date 2026-08-02 --distance 42.2 --time 3:45:00 \
//       [--status Completed|DNF|DNS|Entered] [--report /blog/2026/brisbane-marathon] [--pb]
//
// New files go in subfolders (blog/<year>/, races/<decade>s/) so scripts/import_all.sh never deletes them.
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const { positionals, values } = parseArgs({
	allowPositionals: true,
	options: {
		date: { type: 'string' },
		tags: { type: 'string' },
		distance: { type: 'string' },
		time: { type: 'string' },
		status: { type: 'string', default: 'Completed' },
		report: { type: 'string' },
		pb: { type: 'boolean', default: false },
	},
});
const [kind, ...words] = positionals;
const title = words.join(' ');
if (!['post', 'race'].includes(kind) || !title) {
	console.error('Usage: pnpm new post "Title" [--tags a,b] [--date YYYY-MM-DD]');
	console.error('       pnpm new race "Title" --date YYYY-MM-DD --distance KM --time H:MM:SS [--status S] [--report URL] [--pb]');
	process.exit(1);
}

const date = values.date ?? new Date().toISOString().slice(0, 10);
if (!/^\d{4}-\d\d-\d\d$/.test(date)) throw new Error(`--date must be YYYY-MM-DD, got ${date}`);
const year = date.slice(0, 4);
const slug = title.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
// Quote everything: YAML would otherwise read 3:45:00 as a number of seconds
const q = (s) => JSON.stringify(String(s));

let file, frontmatter, body;
if (kind === 'post') {
	file = join(root, 'src/content/blog', year, `${slug}.md`);
	const tags = values.tags ? values.tags.split(',').map((t) => t.trim()) : [];
	frontmatter = [
		`title: ${q(title)}`,
		`description: ${q('')}  # one-line summary for listings and social cards`,
		`pubDate: ${date}`,
		`tags: [${tags.map(q).join(', ')}]`,
	];
	body = 'Write your post here. Images go in public/images/ and are referenced as ![caption](/images/name.jpg).\n';
} else {
	file = join(root, 'src/content/races', `${year.slice(0, 3)}0s`, `${slug}-${year}.md`);
	const time = values.time && (values.time.split(':').length === 2 ? `0:${values.time}` : values.time);
	frontmatter = [
		`title: ${q(title)}`,
		`pubDate: ${date}`,
		`raceDate: ${date}`,
		`status: ${q(values.status)}  # Completed, DNF, DNS or Entered`,
		time ? `finishTime: ${q(time.padStart(8, '0'))}` : `# finishTime: "03:45:00"`,
		values.distance ? `distanceKm: ${Number(values.distance)}` : `# distanceKm: 42.2  # needed for PBs unless the title contains it`,
		values.pb ? 'pb: true' : '# pb: true  # course/at-the-time PB: bolds the time in race results',
		values.report ? `report: ${q(values.report)}` : '# report: /blog/2026/my-race-report',
	];
	body = '';
}

if (existsSync(file)) {
	console.error(`Already exists: ${relative(root, file)}`);
	process.exit(1);
}
mkdirSync(dirname(file), { recursive: true });
writeFileSync(file, `---\n${frontmatter.join('\n')}\n---\n\n${body}`);
console.log(`Created ${relative(root, file)}`);
