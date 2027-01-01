"""What differs between countries: typical speeds and traffic, road rules, homes and map grids.

The scoring rules are the same everywhere and don't belong here. The United States is the default,
so code that doesn't name a country gives the results it always has.
"""

from dataclasses import dataclass, field, replace

UNITED_STATES_TOWN = {
    "motorway": (50_000, 100_000, 200_000),
    "trunk": (20_000, 35_000, 60_000),
    "primary": (12_000, 22_000, 40_000),
    "secondary": (6_000, 13_000, 25_000),
    "tertiary": (1_500, 4_500, 10_000),
    "unclassified": (400, 1_200, 4_000),
    "residential": (150, 500, 1_500),
    "living_street": (50, 200, 600),
    "service": (30, 150, 600),
    "cycleway": (0, 0, 0),
}
UNITED_STATES_OPEN_COUNTRY = {
    "motorway": (15_000, 35_000, 70_000),
    "trunk": (5_000, 11_000, 25_000),
    "primary": (2_500, 6_000, 14_000),
    "secondary": (800, 2_500, 6_000),
    "tertiary": (250, 900, 2_500),
    "unclassified": (50, 250, 900),
    "residential": (50, 200, 700),
    "living_street": (20, 100, 300),
    "service": (10, 50, 300),
    "cycleway": (0, 0, 0),
}


@dataclass(frozen=True)
class Country:
    name: str
    # Cars per day (low, middle, high) by OSM class, in town and in open country.
    town_traffic: dict = field(repr=False)
    country_traffic: dict = field(repr=False)
    car_trips_per_person: float
    # Typical limits in mph: in the country, in town. None means nobody has measured them yet.
    typical_limit: dict | None = field(repr=False)
    other_limit: float
    # Values of `motor_vehicle` that keep ordinary cars out, and of `access` that keep everyone out.
    no_cars: frozenset = frozenset({"no", "private"})
    no_access: frozenset = frozenset({"private", "no", "customers", "delivery"})
    # Kinds of street whose junctions can be homes: always, and only where people live close by.
    home_streets: frozenset = frozenset({"residential"})
    lived_in_home_streets: frozenset = frozenset()
    european: bool = False  # which sources to read: europe.py, or download.py


UNITED_STATES = Country(
    name="United States",
    town_traffic=UNITED_STATES_TOWN,
    country_traffic=UNITED_STATES_OPEN_COUNTRY,
    car_trips_per_person=2.5,
    # Medians of the mapped limits in California.
    typical_limit={
        "motorway": (65, 65), "trunk": (55, 45), "primary": (55, 40), "secondary": (45, 35),
        "tertiary": (40, 30), "unclassified": (35, 25),
    },
    other_limit=25,
)  # fmt: skip


def scaled(table: dict, factors: dict[str, float]) -> dict:
    """A traffic table with some classes multiplied. Low, middle and high move together."""
    return {
        kind: tuple(round(cars * factors.get(kind, 1)) for cars in levels)
        for kind, levels in table.items()
    }


# Traffic settings fitted to counts in Haute-Garonne. See "France and Italy" in the spec.
FRANCE = replace(
    UNITED_STATES,
    name="France",
    town_traffic=scaled(UNITED_STATES_TOWN, {"primary": 0.42, "secondary": 0.31, "tertiary": 0.39}),
    country_traffic=scaled(
        UNITED_STATES_OPEN_COUNTRY,
        {"primary": 0.74, "secondary": 0.45, "tertiary": 0.20, "unclassified": 1.31},
    ),
    car_trips_per_person=1.75,
    # Middle mapped limits in Haute-Garonne. Country roads count by length.
    typical_limit={
        "motorway": (81, 56),
        "trunk": (68, 43),
        "primary": (50, 31),
        "secondary": (50, 31),
        "tertiary": (50, 19),
        "unclassified": (31, 19),
    },
    other_limit=19,
    no_cars=UNITED_STATES.no_cars | {"permit", "official", "forestry", "agricultural"},
    no_access=UNITED_STATES.no_access | {"forestry", "agricultural"},
    home_streets=frozenset({"residential", "living_street"}),
    lived_in_home_streets=frozenset({"unclassified"}),
    european=True,
)


# Road rules and traffic as in France: nothing is fitted to Italian counts. See the spec.
ITALY = replace(
    FRANCE,
    name="Italy",
    # Middle mapped limits in Liguria. Country roads count by length.
    typical_limit={
        "motorway": (68, 56),
        "trunk": (43, 31),
        "primary": (31, 31),
        "secondary": (31, 31),
        "tertiary": (31, 31),
        "unclassified": (19, 19),
    },
)

# The same, with middle mapped limits in Piedmont. Smaller streets get those of residential ones.
PIEDMONT = replace(
    ITALY,
    typical_limit={
        "motorway": (81, 56),
        "trunk": (56, 43),
        "primary": (43, 31),
        "secondary": (43, 31),
        "tertiary": (31, 31),
        "unclassified": (25, 31),
    },
    other_limit=31,
)

# The same, with middle mapped limits in the provinces of Bologna and Modena.
BOLOGNA = replace(
    ITALY,
    typical_limit={
        "motorway": (81, 56),
        "trunk": (43, 43),
        "primary": (43, 31),
        "secondary": (31, 31),
        "tertiary": (31, 31),
        "unclassified": (31, 31),
    },
    other_limit=19,
)

# The same, with middle mapped limits in the province of Rome.
ROME = replace(
    ITALY,
    typical_limit={
        "motorway": (81, 43),
        "trunk": (56, 31),
        "primary": (37, 31),
        "secondary": (31, 31),
        "tertiary": (31, 31),
        "unclassified": (31, 31),
    },
    other_limit=31,
)

# The French rules and traffic, with middle mapped limits in the province of Girona.
CATALONIA = replace(
    FRANCE,
    name="Spain",
    typical_limit={
        "motorway": (62, 62),
        "trunk": (56, 37),
        "primary": (56, 31),
        "secondary": (50, 25),
        "tertiary": (37, 25),
        "unclassified": (19, 19),
    },
    other_limit=19,
)


# The French rules and traffic, with middle mapped limits around Lisbon.
PORTUGAL = replace(
    FRANCE,
    name="Portugal",
    typical_limit={
        "motorway": (75, 62),
        "trunk": (56, 50),
        "primary": (43, 31),
        "secondary": (31, 31),
        "tertiary": (31, 31),
        "unclassified": (19, 31),
    },
    other_limit=31,
)


@dataclass(frozen=True)
class Region:
    country: Country
    projection: int  # EPSG code of a grid in metres
    # Road extracts to join, if not one named after the region, and the west, south, east and north
    # to keep, in metres. The box reaches past the region, so rides and car trips can cross its edge.
    extracts: tuple[str, ...] = ()
    box: tuple[float, float, float, float] | None = None
    departments: tuple[str, ...] = ()  # in France: homes are only looked for here
    istat: int | None = None  # the same in Italy, the number of the region
    provinces: tuple[int, ...] = ()  # or the numbers of some of its provinces
    spanish_provinces: tuple[str, ...] = ()  # the same in Spain
    portuguese: tuple[str, ...] = ()  # and in Portugal, the numbers of districts or municipalities
    # Scored areas shown together on one map. They share a grid, so nothing is scored again.
    joins: tuple[str, ...] = ()


def joined(regions: dict[str, Region], *names: str) -> Region:
    """One map of several scored areas."""
    parts = [regions[name] for name in names]
    if len({(part.country.name, part.projection) for part in parts}) > 1:
        raise ValueError(f"{names} don't share rules and a grid")
    departments = sum((part.departments for part in parts), ())
    return Region(parts[0].country, parts[0].projection, departments=departments, joins=names)


# Haute-Garonne and 45 km around it, on the French grid.
HAUTE_GARONNE_BOX = (446_000, 6_134_000, 668_000, 6_360_000)
# The two departments kept aside to test the traffic settings, with the same margin.
ISERE_BOX = (791_000, 6_358_000, 1_010_000, 6_579_000)
PYRENEES_ATLANTIQUES_BOX = (267_000, 6_148_000, 504_000, 6_329_000)
# Its neighbors: Hautes-Pyrénées and Gers in the west, and Ariège, Aude and Tarn in the east.
WEST_BOX = (383_000, 6_134_000, 600_000, 6_379_000)
# From there to the Atlantic: Pyrénées-Atlantiques and Landes.
ATLANTIC_BOX = (267_000, 6_148_000, 515_000, 6_432_000)
# Gironde, for Bordeaux.
GIRONDE_BOX = (316_000, 6_304_000, 533_000, 6_551_000)
# Ille-et-Vilaine, for Rennes.
RENNES_BOX = (260_000, 6_693_000, 446_000, 6_902_000)
# Bas-Rhin and Haut-Rhin, for Strasbourg.
ALSACE_BOX = (942_000, 6_665_000, 1_128_000, 6_941_000)
# Rhône, Ain and Isère, for Lyon.
LYON_BOX = (751_000, 6_358_000, 1_011_000, 6_650_000)
EAST_BOX = (477_000, 6_119_000, 765_000, 6_390_000)
# From there to the Mediterranean.
PYRENEES_ORIENTALES_BOX = (550_000, 6_090_000, 760_000, 6_248_000)
# Maine-et-Loire, Indre-et-Loire, Loir-et-Cher and Loiret, for the Loire valley.
LOIRE_BOX = (326_000, 6_583_000, 755_000, 6_851_000)
# The province of Girona, on the French grid like the Pyrenees areas beside it.
GIRONA_BOX = (550_000, 6_015_000, 772_000, 6_201_000)
# Liguria and at least 45 km around it, and Tuscany for its traffic counts, on the UTM 32 grid.
LIGURIA_BOX = (334_000, 4_803_000, 630_000, 4_993_000)
PIEDMONT_BOX = (268_000, 4_834_000, 562_000, 5_191_000)
# The provinces of Bologna and Modena.
BOLOGNA_BOX = (572_000, 4_835_000, 772_000, 5_026_000)
# The province of Rome, with the Castelli Romani.
ROME_BOX = (680_000, 4_546_000, 902_000, 4_734_000)
# The district of Lisbon and the rest of its metropolitan area, on Portugal's own grid.
LISBON_BOX = (-164_000, -185_000, 14_000, 7_000)
TUSCANY_BOX = (540_000, 4_660_000, 790_000, 4_950_000)

REGIONS = {
    "california": Region(UNITED_STATES, 3310),
    "oregon": Region(UNITED_STATES, 2991),
    "georgia": Region(UNITED_STATES, 26967),
    "washington": Region(UNITED_STATES, 32149),
    "pennsylvania": Region(UNITED_STATES, 32129),
    "haute-garonne": Region(
        FRANCE,
        2154,
        ("midi-pyrenees", "aquitaine", "languedoc-roussillon", "cataluna", "aragon"),
        HAUTE_GARONNE_BOX,
        ("31",),
    ),
    "isere": Region(FRANCE, 2154, ("rhone-alpes", "provence-alpes-cote-d-azur"), ISERE_BOX),
    "pyrenees-atlantiques": Region(
        FRANCE,
        2154,
        ("aquitaine", "midi-pyrenees", "navarra", "pais-vasco", "aragon"),
        PYRENEES_ATLANTIQUES_BOX,
    ),
    "hautes-pyrenees-gers": Region(
        FRANCE,
        2154,
        ("midi-pyrenees", "aquitaine", "aragon", "cataluna", "navarra"),
        WEST_BOX,
        ("65", "32"),
    ),
    "pyrenees-atlantiques-landes": Region(
        FRANCE,
        2154,
        ("aquitaine", "midi-pyrenees", "navarra", "pais-vasco", "aragon"),
        ATLANTIC_BOX,
        ("64", "40"),
    ),
    "gironde": Region(
        FRANCE,
        2154,
        ("aquitaine", "poitou-charentes", "midi-pyrenees"),
        GIRONDE_BOX,
        ("33",),
    ),
    "ille-et-vilaine": Region(
        FRANCE,
        2154,
        ("bretagne", "pays-de-la-loire", "basse-normandie"),
        RENNES_BOX,
        ("35",),
    ),
    "alsace": Region(
        FRANCE,
        2154,
        (
            "alsace",
            "lorraine",
            "franche-comte",
            "baden-wuerttemberg",
            "rheinland-pfalz",
            "switzerland",
        ),
        ALSACE_BOX,
        ("67", "68"),
    ),
    "rhone-ain-isere": Region(
        FRANCE,
        2154,
        (
            "rhone-alpes",
            "auvergne",
            "bourgogne",
            "franche-comte",
            "provence-alpes-cote-d-azur",
            "switzerland",
            "nord-ovest",
        ),
        LYON_BOX,
        ("69", "01", "38"),
    ),
    "loire-valley": Region(
        FRANCE,
        2154,
        (
            "centre",
            "pays-de-la-loire",
            "poitou-charentes",
            "basse-normandie",
            "haute-normandie",
            "ile-de-france",
            "bourgogne",
            "auvergne",
            "limousin",
            "bretagne",
            "champagne-ardenne",
        ),
        LOIRE_BOX,
        ("49", "37", "41", "45"),
    ),
    "girona": Region(
        CATALONIA,
        2154,
        ("cataluna", "languedoc-roussillon", "midi-pyrenees"),
        GIRONA_BOX,
        spanish_provinces=("17",),
    ),
    "ariege-aude-tarn": Region(
        FRANCE,
        2154,
        ("midi-pyrenees", "languedoc-roussillon", "cataluna"),
        EAST_BOX,
        ("09", "11", "81"),
    ),
    "pyrenees-orientales": Region(
        FRANCE,
        2154,
        ("languedoc-roussillon", "midi-pyrenees", "cataluna"),
        PYRENEES_ORIENTALES_BOX,
        ("66",),
    ),
    "piedmont": Region(
        PIEDMONT,
        32632,
        ("nord-ovest", "nord-est", "rhone-alpes", "provence-alpes-cote-d-azur", "switzerland"),
        PIEDMONT_BOX,
        istat=1,
    ),
    "liguria": Region(
        ITALY,
        32632,
        ("nord-ovest", "nord-est", "centro", "provence-alpes-cote-d-azur"),
        LIGURIA_BOX,
        istat=7,
    ),
    "bologna-modena": Region(
        BOLOGNA,
        32632,
        ("nord-est", "nord-ovest", "centro"),
        BOLOGNA_BOX,
        istat=8,
        provinces=(37, 36),
    ),
    "rome": Region(ROME, 32632, ("centro", "sud"), ROME_BOX, istat=12, provinces=(58,)),
    "lisbon": Region(
        PORTUGAL,
        3763,
        ("portugal",),
        LISBON_BOX,
        # Lisbon, and then Alcochete, Almada, Barreiro, Moita, Montijo, Palmela, Seixal, Sesimbra
        # and Setúbal.
        portuguese=("11", "1502", "1503", "1504", "1506", "1507", "1508", "1510", "1511", "1512"),
    ),
    "tuscany": Region(ITALY, 32632, ("centro", "nord-est", "nord-ovest"), TUSCANY_BOX, istat=9),
}
REGIONS |= {
    "pyrenees-west": joined(REGIONS, "pyrenees-atlantiques-landes"),
    "pyrenees-center": joined(REGIONS, "hautes-pyrenees-gers", "haute-garonne"),
    "pyrenees-east": joined(REGIONS, "ariege-aude-tarn", "pyrenees-orientales"),
}
