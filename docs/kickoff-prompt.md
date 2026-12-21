# Kickoff prompt

Paste everything below the line into a new Claude Code session in this repository, in plan mode.

---

I want to plan cycling-utopia, a model that scores and ranks places for road cycling as a sport, first across the US and later Europe. Read README.md first. Don't write any model code in this session. The outputs are an interview, then a plan I approve.

## What I'm after

- **The question:** where are the overlooked places I should visit, or even move to?
- **North Star:** Redwood City and Woodside, California, west to the ocean. Quiet roads, hard climbs, forest, clean air, excellent weather.
- **Second reference:** Atlanta. Old neighborhoods joined by quiet roads that cross the busy roads instead of following them, rolling foothills instead of flat, irregular instead of gridded.
- **Central hypothesis:** the quiet connector matters most. It has little car traffic but links places together, unlike main roads (busy) and cul-de-sacs (quiet, but lead nowhere).
- **Me as a rider:** I don't want to assume big mountains or five-hour days. Others will, so rider preferences must be adjustable, not baked in.
- **Audience:** me first, then a blog post and a public GitHub repo.

## Step 1: Interview me

Grill me before you plan. Ask a few questions at a time, follow up on vague answers, and push back when I contradict myself. Offer a default when I'm unsure. Start with whatever would change the plan most. Cover at least:

- **Unit of ranking:** a road, a loop, a town, or "everything rideable from this front door"? Visiting and relocating may need different answers.
- **My riding:** typical distance, time, climbing, gradients I enjoy or dread, group or solo, tolerance for traffic, gravel, repetition, and stop signs.
- **Known places:** 10 to 20 places I've ridden, rated, including mediocre and bad ones, and pairs where I can say which is better and why. Agree which ones are held out for testing before any model exists.
- **Deal-breakers versus trade-offs:** can great climbs make up for bad air, or does some level of traffic, smoke, heat or ice rule a place out?
- **Relocation:** do housing cost, jobs, airports, healthcare or a riding community belong in the score, in a separate filter, or nowhere?
- **Practical limits:** budget, hours per week, deadline for a first post, and my laptop's capacity.
- **What I've overlooked:** for example driver behavior and crash history, shoulders and sight lines, pavement, dogs, daylight, wildfire smoke seasons, water and café stops, tourist traffic at weekends, and whether a quiet road is actually public.

## Step 2: Check the data

Verify each source from its own documentation: what it covers, resolution, size, cost, license, and whether I may use it for machine learning and publish results derived from it. Mark anything you couldn't confirm. Starting points and known concerns:

- **Roads:** OpenStreetMap. Check how complete surface, speed limit, lane and access tags are in rural areas.
- **Traffic:** FHWA HPMS and state traffic counts. Counts are concentrated on larger roads, so the quiet roads I care about most are probably the least measured. That is a core modeling problem, not a footnote.
- **Popularity:** Suunto and Strava heatmaps, and anything more open, such as public OSM GPS traces. I found no public Suunto heatmap API, and Suunto says it doesn't offer API access for personal use. Do not scrape tiles. Tell me what permission I'd need, and design a model that works without heatmaps.
- **My rides:** Strava's API agreement restricts AI and machine learning use of API data. Check the current text, and check whether my own bulk account export or original device files are a cleaner route. Before any of my ride data enters this session, tell me what would be read and let me decide.
- **Everything else:** elevation, tree cover and land cover, climate, air quality and smoke, crashes, population. Prefer sources with a European equivalent.

## Step 3: Propose the scoring

- Define each component as something computable, with its unit, scale and expected failure cases. Show them as a radar chart if that works, but don't rank by the chart's area, which depends on the order of the axes. Consider whether a weak component should drag down the total more than an average would.
- Give a precise definition of a quiet connector and compare at least two. Ideas to test: betweenness at riding distances combined with low estimated car traffic; dropping dead-end branches; how often a quiet route crosses arterials versus how far it runs along them; how many distinct good loops start from a point; street-orientation entropy for grid versus irregular layouts.
- Review the literature on estimating traffic on unmeasured roads, bicycle level of traffic stress, and street network analysis. Cite what you actually read.
- Start with the simplest transparent model. Graph neural networks or transformers have to beat it on held-out data to earn a place. Say what labels they would learn from, since a handful of rated places won't train one.
- Heatmaps show where cyclists already are, not where riding is good. Popularity follows population and app use. Since the goal is overlooked places, explain how you would correct for that, and consider using popularity only for validation.

## Step 4: Plan the validation

Decide in advance what would convince us the model is wrong. At a minimum:

- Woodside and Atlanta score well for the reasons I gave, not by accident.
- Places known to be poor score poorly, and held-out places land roughly where I'd put them.
- Rankings are stable under reasonable changes to the weights, and reported with uncertainty.
- It isn't just rediscovering wealthy areas, or places with better OSM mapping.
- At least one overlooked place gets checked independently, ideally by riding it.

## Step 5: Write the plan

Save it to docs/plan.md after I approve it. I'd like:

1. A first milestone small enough to finish soon: the Woodside area, Atlanta, and one mediocre place I know, scored on my laptop and shown on a simple map.
2. Later milestones: one state, the US, then Europe. Each needs a clear test for moving on.
3. A compute plan based on measured runtime and storage from the first milestone. Use AWS or parallel agents only where those numbers show the laptop isn't enough, with a cost estimate.
4. A recommendation for the interactive map, with adjustable weights, that can also be embedded in a blog post.
5. The biggest risks, the open decisions, and what you would cut first.

Begin with the interview.
