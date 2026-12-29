# cycling-utopia

Where should a road cyclist live?

cycling-utopia scores places by the rides you can do from home. It picks random homes, searches the road network for the best real rides from each front door, and scores those rides from start to finish.

- **See the maps:** [marcoviero.com/cycling-utopia](https://www.marcoviero.com/cycling-utopia/state.html)
- **Read the story:** [Where Should a Cyclist Live?](http://www.correlatednoise.com/cycling/2026/12/24/where-should-a-cyclist-live.html)

## How a place is scored

Each ride gets five scores from 0 to 1, combined so that one weak spot drags the whole ride down:

| Ingredient | Weight |
| --- | --- |
| Quiet riding | 45 |
| Climbing | 15 |
| Scenery | 15 |
| Good weather | 15 |
| Few stops | 10 |

Rides that spend too long in miserable places lose points, and so do homes with only one good ride. A place gets the median score of its homes.

[docs/scoring-spec.md](docs/scoring-spec.md) has every rule, every change and every result, including the predictions that failed.

New to the code? Start with the [code guide](docs/code-guide.md), a two-hour walk through it.

## What to be careful about

- The rules were shaped by one rider's opinions of a few places. Agreement with that rider isn't proof.
- Most traffic numbers are estimates, and quiet roads are the least measured. Every road has a low, middle and high estimate.
- The model is no better than road type at spotting a quiet road. Use it to compare places, not to judge a single road.
- Many road surfaces are estimated too.
- Roads stop at the state line, so places near a border may score too low.

## Try it

You need [uv](https://docs.astral.sh/uv/), which installs the right Python (3.15) for you.

```sh
git clone https://github.com/marcoviero/cycling-utopia.git
cd cycling-utopia
uv sync
uv run pytest
```

The tests use small made-up towns, so they need no downloaded data.

**The scores can't be reproduced from a clone alone.** The road, elevation, land cover, weather and traffic data isn't in this repository, because it's large and separately licensed. [data/README.md](data/README.md) lists each source and its terms. To download the data for one place and score it:

```sh
uv run python -m cycling_utopia.download woodside
uv run python -m cycling_utopia.build woodside
```

Expect a large download (California's roads alone are 1.3 GB) and a long, heavy run. A few sources were fetched by hand, as noted in the list. Scoring a whole state takes several more steps, each described at the top of its file in `src/cycling_utopia/`.

## Layout

| Path | Contents |
| --- | --- |
| `src/cycling_utopia/` | The model |
| `tests/` | Tests, including the made-up towns |
| `docs/` | The scoring rules and results, the original plan, and hand-labeled roads |
| `site/` | The map pages. Their data files are built by the code and aren't in git |
| `data/` | The list of sources. The data itself stays on your machine |

## Tell me where it's wrong

If you ride somewhere the model gets badly wrong, open an issue and say where and why. Please don't include your home address or a ride file that starts there.

## License and credits

The code is under the [MIT License](LICENSE). The data isn't covered by it.

Roads are © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, and the scored data on the map pages is available under the [Open Database License](https://opendatacommons.org/licenses/odbl/). Other data comes from USGS 3DEP, NLCD (MRLC), gridMET, FHWA HPMS, Caltrans, the City of Los Angeles, the US Forest Service, the Bureau of Land Management, the US Census Bureau and GHSL (European Commission, JRC).
