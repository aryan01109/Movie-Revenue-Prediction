"""
Inflation Adjustment Utility
Provides real historical US CPI-U (Consumer Price Index for All Urban Consumers)
from 1970 to 2026 to normalize all historical dollar figures to constant 2026 dollars.
"""

from typing import Union
import pandas as pd

# Annual Average CPI-U index (Base 1982-1984 = 100) from US Bureau of Labor Statistics
# 2025-2026 figures projected at standard federal baseline
CPI_ANNUAL_DATA = {
    1970: 38.8, 1971: 40.5, 1972: 41.8, 1973: 44.4, 1974: 49.3,
    1975: 53.8, 1976: 56.9, 1977: 60.6, 1978: 65.2, 1979: 72.6,
    1980: 82.4, 1981: 90.9, 1982: 96.5, 1983: 99.6, 1984: 103.9,
    1985: 107.6, 1986: 109.6, 1987: 113.6, 1988: 118.3, 1989: 124.0,
    1990: 130.7, 1991: 136.2, 1992: 140.3, 1993: 144.5, 1994: 148.2,
    1995: 152.4, 1996: 156.9, 1997: 160.5, 1998: 163.0, 1999: 166.6,
    2000: 172.2, 2001: 177.1, 2002: 179.9, 2003: 184.0, 2004: 188.9,
    2005: 195.3, 2006: 201.6, 2007: 207.3, 2008: 215.3, 2009: 214.5,
    2010: 218.1, 2011: 224.9, 2012: 229.6, 2013: 233.0, 2014: 236.7,
    2015: 237.0, 2016: 240.0, 2017: 245.1, 2018: 251.1, 2019: 255.7,
    2020: 258.8, 2021: 271.0, 2022: 292.7, 2023: 304.7, 2024: 314.2,
    2025: 323.5, 2026: 331.0
}

BASE_CPI_2026 = CPI_ANNUAL_DATA[2026]


def get_cpi(year: int) -> float:
    """Retrieve CPI for a given year with boundary clamping."""
    if year < 1970:
        return CPI_ANNUAL_DATA[1970]
    elif year > 2026:
        return CPI_ANNUAL_DATA[2026]
    return CPI_ANNUAL_DATA.get(year, CPI_ANNUAL_DATA[2026])


def get_inflation_factor(from_year: int, to_year: int = 2026) -> float:
    """
    Compute the multiplier to convert dollars from `from_year` into `to_year` dollars.
    Example: 1997 Titanic dollar adjusted to 2026 = amount * (CPI_2026 / CPI_1997)
    """
    cpi_from = get_cpi(from_year)
    cpi_to = get_cpi(to_year)
    return cpi_to / cpi_from


def adjust_for_inflation(amount: Union[float, int, pd.Series], from_year: Union[int, pd.Series], to_year: int = 2026):
    """
    Adjust monetary figures to constant dollars.
    Works for scalars and pandas Series.
    """
    if isinstance(amount, pd.Series) and isinstance(from_year, pd.Series):
        factors = from_year.map(lambda y: get_inflation_factor(int(y) if pd.notnull(y) else 2026, to_year))
        return amount * factors
    elif isinstance(amount, (float, int)):
        if pd.isna(amount) or amount <= 0:
            return amount
        factor = get_inflation_factor(int(from_year) if from_year else 2026, to_year)
        return float(amount * factor)
    return amount
