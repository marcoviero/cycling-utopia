# cycling-utopia

Where are the best places to ride a road bike, and which of them has nobody noticed?

cycling-utopia aims to score and rank places for road cycling as a sport, first across the United States and later Europe, using open map, elevation, traffic, climate and air-quality data.

**Status: planning.** There is no working model yet. [docs/kickoff-prompt.md](docs/kickoff-prompt.md) is the brief that starts the design work.

## The idea

The reference point is Redwood City and Woodside, California, west over the hills to the Pacific: quiet roads, hard climbs, forest, clean air and good weather. Atlanta is a second, different example: old neighborhoods in rolling foothills, joined by quiet streets that cross the busy roads instead of running along them.

What they share is a type of road that most maps don't label: the **quiet connector**. It carries little traffic, but it goes somewhere. Arterials go somewhere but are unpleasant to ride, and cul-de-sacs are quiet but lead nowhere. A central hypothesis of this project is that a dense, unstructured network of quiet connectors is much of what makes a place great to ride.

Other candidate ingredients are climbing, scenery, pavement, weather, air quality and safety. Riders weigh these differently, so the weights are meant to be adjustable.

## Setup

Requires [uv](https://docs.astral.sh/uv/). It installs the right Python (3.15) for you.

```sh
git clone https://github.com/marcoviero/cycling-utopia.git
cd cycling-utopia
uv sync
uv run pytest
```

## Layout

| Path | Contents |
| --- | --- |
| `src/cycling_utopia/` | The Python package |
| `tests/` | Tests |
| `docs/` | Plans and design notes |
| `data/` | Local data, not tracked by git (see [data/README.md](data/README.md)) |

## Data and privacy

Map data comes from [OpenStreetMap](https://www.openstreetmap.org/copyright), © OpenStreetMap contributors, under the Open Database License. Personal ride files are never committed.
