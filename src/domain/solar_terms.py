"""Moments at which the Sun reaches a given apparent longitude. Pure functions, no I/O.

Longitude of the Earth: VSOP87 version D (Bretagnon and Francou, 1988), truncated, copied from
https://ftp.imcce.fr/pub/ephem/planets/vsop87/VSOP87D.ear. Reduction to the apparent place
(FK5, nutation, aberration) after J. Meeus, Astronomical Algorithms, chapters 22 and 25.
Delta T: Espenak and Meeus,
https://eclipse.gsfc.nasa.gov/SEhelp/deltatpoly2004.html.
Accuracy is about a minute for recent decades. Delta T after today is a forecast, so the
far future is less certain.
"""

import math
from datetime import datetime, timedelta
from functools import lru_cache

_J2000 = datetime(2000, 1, 1, 12)
_ARCSEC = math.pi / 648000
_DEGREES_PER_DAY = 360 / 365.2422
_LOCAL = timedelta(hours=7)

# Terms (A, B, C) of A*cos(B + C*t), one group for each power of t in Julian millennia.
_L = (
    (  # t**0
        (1.75347045673, 0.00000000000, 0.00000000000),
        (0.03341656456, 4.66925680417, 6283.07584999140),
        (0.00034894275, 4.62610241759, 12566.15169998280),
        (0.00003417571, 2.82886579606, 3.52311834900),
        (0.00003497056, 2.74411800971, 5753.38488489680),
        (0.00003135896, 3.62767041758, 77713.77146812050),
        (0.00002676218, 4.41808351397, 7860.41939243920),
        (0.00002342687, 6.13516237631, 3930.20969621960),
        (0.00001273166, 2.03709655772, 529.69096509460),
        (0.00001324292, 0.74246356352, 11506.76976979360),
        (0.00000901855, 2.04505443513, 26.29831979980),
        (0.00001199167, 1.10962944315, 1577.34354244780),
        (0.00000857223, 3.50849156957, 398.14900340820),
        (0.00000779786, 1.17882652114, 5223.69391980220),
        (0.00000990250, 5.23268129594, 5884.92684658320),
        (0.00000753141, 2.53339053818, 5507.55323866740),
        (0.00000505264, 4.58292563052, 18849.22754997420),
        (0.00000492379, 4.20506639861, 775.52261132400),
        (0.00000356655, 2.91954116867, 0.06731030280),
        (0.00000284125, 1.89869034186, 796.29800681640),
        (0.00000242810, 0.34481140906, 5486.77784317500),
        (0.00000317087, 5.84901952218, 11790.62908865880),
        (0.00000271039, 0.31488607649, 10977.07880469900),
        (0.00000206160, 4.80646606059, 2544.31441988340),
        (0.00000205385, 1.86947813692, 5573.14280143310),
        (0.00000202261, 2.45767795458, 6069.77675455340),
        (0.00000126184, 1.08302630210, 20.77539549240),
        (0.00000155516, 0.83306073807, 213.29909543800),
        (0.00000115132, 0.64544911683, 0.98032106820),
        (0.00000102851, 0.63599846727, 4694.00295470760),
        (0.00000101724, 4.26679821365, 7.11354700080),
        (0.00000099206, 6.20992940258, 2146.16541647520),
        (0.00000132212, 3.41118275555, 2942.46342329160),
        (0.00000097607, 0.68101272270, 155.42039943420),
        (0.00000085128, 1.29870743025, 6275.96230299060),
        (0.00000074651, 1.75508916159, 5088.62883976680),
        (0.00000101895, 0.97569221824, 15720.83878487840),
        (0.00000084711, 3.67080093025, 71430.69561812909),
        (0.00000073547, 4.67926565481, 801.82093112380),
        (0.00000073874, 3.50319443167, 3154.68708489560),
        (0.00000078756, 3.03698313141, 12036.46073488820),
        (0.00000079637, 1.80791330700, 17260.15465469040),
        (0.00000085803, 5.98322631256, 161000.68573767410),
        (0.00000056963, 2.78430398043, 6286.59896834040),
        (0.00000061148, 1.81839811024, 7084.89678111520),
        (0.00000069627, 0.83297596966, 9437.76293488700),
        (0.00000056116, 4.38694880779, 14143.49524243060),
        (0.00000062449, 3.97763880587, 8827.39026987480),
        (0.00000051145, 0.28306864501, 5856.47765911540),
        (0.00000055577, 3.47006009062, 6279.55273164240),
        (0.00000041036, 5.36817351402, 8429.24126646660),
        (0.00000051605, 1.33282746983, 1748.01641306700),
        (0.00000051992, 0.18914945834, 12139.55350910680),
        (0.00000049000, 0.48735065033, 1194.44701022460),
        (0.00000039200, 6.16832995016, 10447.38783960440),
        (0.00000035566, 1.77597314691, 6812.76681508600),
        (0.00000036770, 6.04133859347, 10213.28554621100),
        (0.00000036596, 2.56955238628, 1059.38193018920),
        (0.00000033291, 0.59309499459, 17789.84561978500),
        (0.00000035954, 1.70876111898, 2352.86615377180),
        (0.00000040938, 2.39850881707, 19651.04848109800),
        (0.00000030047, 2.73975123935, 1349.86740965880),
        (0.00000030412, 0.44294464135, 83996.84731811189),
    ),
    (  # t**1
        (6283.31966747491, 0.00000000000, 0.00000000000),
        (0.00206058863, 2.67823455584, 6283.07584999140),
        (0.00004303430, 2.63512650414, 12566.15169998280),
        (0.00000425264, 1.59046980729, 3.52311834900),
    ),
    (  # t**2
        (0.00052918870, 0.00000000000, 0.00000000000),
        (0.00008719837, 1.07209665242, 6283.07584999140),
    ),
)

# The twelve terms that open a Bát Tự month, from Lập Xuân: name and solar longitude.
JIE = (
    ("Lập Xuân", 315),
    ("Kinh Trập", 345),
    ("Thanh Minh", 15),
    ("Lập Hạ", 45),
    ("Mang Chủng", 75),
    ("Tiểu Thử", 105),
    ("Lập Thu", 135),
    ("Bạch Lộ", 165),
    ("Hàn Lộ", 195),
    ("Lập Đông", 225),
    ("Đại Tuyết", 255),
    ("Tiểu Hàn", 285),
)


def delta_t(year: float) -> float:
    """TT minus UT in seconds, for years 1899 to 2150."""
    if year < 1900:
        t = year - 1860
        return (
            7.62 + 0.5737 * t - 0.251754 * t**2 + 0.01680668 * t**3
            - 0.0004473624 * t**4 + t**5 / 233174
        )  # fmt: skip
    if year < 1920:
        t = year - 1900
        return -2.79 + 1.494119 * t - 0.0598939 * t**2 + 0.0061966 * t**3 - 0.000197 * t**4
    if year < 1941:
        t = year - 1920
        return 21.20 + 0.84493 * t - 0.076100 * t**2 + 0.0020936 * t**3
    if year < 1961:
        t = year - 1950
        return 29.07 + 0.407 * t - t**2 / 233 + t**3 / 2547
    if year < 1986:
        t = year - 1975
        return 45.45 + 1.067 * t - t**2 / 260 - t**3 / 718
    if year < 2005:
        t = year - 2000
        return (
            63.86 + 0.3345 * t - 0.060374 * t**2 + 0.0017275 * t**3
            + 0.000651814 * t**4 + 0.00002373599 * t**5
        )  # fmt: skip
    if year < 2050:
        t = year - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t**2
    return -20 + 32 * ((year - 1820) / 100) ** 2 - 0.5628 * (2150 - year)


def apparent_longitude(days: float) -> float:
    """Apparent geocentric longitude of the Sun in degrees, `days` of TT after J2000.0."""
    millennia = days / 365250
    earth = sum(
        millennia**power * sum(a * math.cos(b + c * millennia) for a, b, c in terms)
        for power, terms in enumerate(_L)
    )
    century = days / 36525
    anomaly = math.radians(357.52911 + 35999.05029 * century)
    distance = 1.000001018 - 0.016708634 * math.cos(anomaly) - 0.000139589 * math.cos(2 * anomaly)
    node = math.radians(125.04452 - 1934.136261 * century)
    sun = math.radians(280.4665 + 36000.7698 * century)
    moon = math.radians(218.3165 + 481267.8813 * century)
    nutation = (
        -17.20 * math.sin(node)
        - 1.32 * math.sin(2 * sun)
        - 0.23 * math.sin(2 * moon)
        + 0.21 * math.sin(2 * node)
    )
    correction = nutation - 0.09033 - 20.4898 / distance
    return math.degrees(earth + math.pi + correction * _ARCSEC) % 360


@lru_cache(maxsize=4096)
def term_moment(year: int, longitude: int) -> datetime:
    """Vietnam time (UTC+7), to the minute, at which the Sun reaches the longitude.

    `year` is the civil year in which that moment falls.
    """
    # The Sun is near 280 degrees on 1 January. Start from the mean motion, then settle.
    start = datetime(year, 1, 1)
    days = (start - _J2000).days + ((longitude - 280) % 360) / _DEGREES_PER_DAY
    for _ in range(8):
        gap = (longitude - apparent_longitude(days) + 180) % 360 - 180
        days += gap / _DEGREES_PER_DAY
    terrestrial = _J2000 + timedelta(days=days)
    decimal = terrestrial.year + (terrestrial.month - 0.5) / 12
    local = terrestrial - timedelta(seconds=delta_t(decimal)) + _LOCAL
    return (local + timedelta(seconds=30)).replace(second=0, microsecond=0)


def jie_of_year(year: int) -> tuple[tuple[datetime, int], ...]:
    """The twelve month-opening terms of a civil year in time order, with their JIE index."""
    return tuple(sorted((term_moment(year, longitude), i) for i, (_, longitude) in enumerate(JIE)))
