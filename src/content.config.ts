import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const common = {
	title: z.string(),
	description: z.string().optional(),
	pubDate: z.coerce.date(),
	updatedDate: z.coerce.date().optional(),
	tags: z.array(z.string()).optional(),
	// Octopress-era activity charts (d3 v2 + public/assets/activity)
	dataUrl: z.string().optional(),
	usesD3: z.boolean().optional(),
};

const md = (dir: string) => glob({ base: `./src/content/${dir}`, pattern: '**/*.{md,mdx}' });

const blog = defineCollection({
	// Posts live in year folders (blog/2014/foo.md) but URLs stay flat: /blog/foo/
	loader: glob({
		base: './src/content/blog',
		pattern: '**/*.{md,mdx}',
		generateId: ({ entry }) => entry.replace(/^\d{4}\//, '').replace(/\.mdx?$/, ''),
	}),
	schema: z.object({
		...common,
		distance: z.string().optional(),
		duration: z.string().optional(),
	}),
});

const pages = defineCollection({
	loader: md('pages'),
	schema: z.object({
		...common,
		kind: z.enum(['page', 'checklist', 'trainingplan']).default('page'),
	}),
});

const races = defineCollection({
	loader: md('races'),
	schema: z.object({
		...common,
		raceDate: z.coerce.date().optional(),
		status: z.string().optional(),
		finishTime: z.string().optional(),
		distanceKm: z.number().optional(), // used for PBs; falls back to the sum of parts
		pb: z.boolean().optional(),
		report: z.string().optional(),
		parts: z
			.array(
				z.object({
					name: z.string(),
					discipline: z.string().optional(),
					distanceKm: z.number().optional(),
					order: z.number().optional(),
					time: z.string().optional(),
				}),
			)
			.default([]),
	}),
});

const training = defineCollection({
	loader: md('training'),
	schema: z.object({
		...common,
		trainingDate: z.coerce.date().optional(),
		duration: z.string().optional(),
		purpose: z.string().optional(),
		discipline: z.string().optional(),
		distanceKm: z.number().optional(),
		pace: z.string().optional(),
	}),
});

export const collections = { blog, pages, races, training };
