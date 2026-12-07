Data sources and measurement
============================

All study times use Beijing time (UTC+8). A start time determines the
station-day and station-hour to which a session belongs. The tariff
calculation follows the full connection across midnight, counting only
the part that overlaps each tariff period. In each time window the
opening instant is included and the closing instant is excluded.

Charging sessions and prices
----------------------------

Runlong Liu, Yiyan Li, Naiwang Guo, Dezhi Li, Haini Qu, Zhenghao Zhou,
Yike Guo, Zheng Yan and Jincheng Liu released `MP-EVData, version 3 <https://doi.org/10.6084/m9.figshare.29882366.v3>`_
on Figshare. The `data descriptor <https://doi.org/10.1038/s41597-026-07273-5>`_
describes the release and specifies `CC BY 4.0 <https://creativecommons.org/licenses/by/4.0/>`_
for the dataset. Consult the original record for the applicable terms
when reusing the files. Shanghai Jiao Tong University and the other
participating institutions retain credit for their work.

The analysis reads only two files from the deposit. Their Figshare file
identifiers are 57103445 (``charging session.xlsx``) and 57103421
(``price.xlsx``). The first supplies equipment information, connection
times, disconnection times and energy in kWh. The second supplies the
calendar of station prices. The downloader verifies sizes and SHA-256
digests in ``analysis/sources.py``. Neither workbook is distributed here.

The session workbook contains 671,774 measured connections across ten stations.
The eight full-year stations contribute 650,599 records before cleaning.
Removing 467 duplicates, 378 invalid records and 23,449 short sessions
leaves 626,305 effective sessions. An effective session lasts more than
five minutes and supplies more than 1 kWh. A short session alone does
not establish a failed charging attempt.

* A1 and A2 serve taxis. A3 and A4 are bus depots. A5 and A6 serve
  residential parking. A7 charges batteries within a swapping station,
  so each record describes charging a battery on the rack.
  A9 serves heavy-duty trucks.
* A8 is retained for the exclusion check. Of its 8,211 sessions, 7,560
  were short and 578 of the remaining 651 exceeded the energy implied
  by the listed power and connection duration.
* The second truck station, A10, contributes a separate October–December
  comparison for Kong-rey. It does not enter the full-year estimates.
* The tariff analysis excludes A5 because more than 10% of its effective
  sessions violate the power limit. Across seven stations, 607,805
  effective sessions satisfy the individual power constraint. A7 uses
  the listed station capacity of 2,000 kW as a ceiling for a single
  connection. No shared station constraint is imposed on concurrent
  sessions.

Weather
-------

The repository contains two study-level series. The optional script
``analysis/weather_sources.py`` reads the public archives afresh and
compares the reconstructed values with these files. A change at the
source leaves the distributed inputs intact. The script contains the
request parameters and all time conversions.

Daily temperature
~~~~~~~~~~~~~~~~~

``data/airport_days.csv`` contains the local date, each airport's daily
maximum in °C, the number of observed hours after supplementation
(``_n``) and an indicator for days requiring a second archive
(``_supplement``). The exposure is the arithmetic mean of the two daily
maxima. This measure gives 43 days at or above 35 °C, including 20 days
at or above 37 °C.

The primary source is the `NOAA Integrated Surface Database <https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database>`_,
using the global hourly records for Hongqiao (58367099999) and Pudong
(58321199999). The preceding UTC year supplies the first eight local
hours. The procedure drops missing temperatures and quality codes 2,
3, 6 and 7, then takes the maximum within each local hour. On days
with fewer than 18 valid hours it supplements gaps using the same
airport's reports in the `Iowa Environmental Mesonet archive <https://mesonet.agron.iastate.edu/request/download.phtml>`_
(ZSSS and ZSPD, respectively). Fourteen dates require supplementation.
The archive sensitivity analysis omits those dates. No individual
airport report is redistributed.

Hourly precipitation
~~~~~~~~~~~~~~~~~~~~

``data/precipitation.csv`` gives precipitation in mm for the local hour
beginning at ``hour``. The study averages nine ERA5 grid cells over the
three latitudes 31.00°, 31.25° and 31.50° N and three longitudes
121.25°, 121.50° and 121.75° E. The archive time labels the end of an
accumulation. For example, an accumulation ending at 17:00 UTC covers
the first hour of the next local day.

The rainfall series contains modified Copernicus Climate Change Service
information for 2024. Data from the `ERA5 hourly single-level archive <https://doi.org/10.24381/cds.adbb2d47>`_
were distributed by `Open-Meteo <https://open-meteo.com/>`_ under `Creative Commons Attribution 4.0 <https://creativecommons.org/licenses/by/4.0/>`_.
The study used the ERA5 model, nearest grid cells, 0.1 mm inputs,
a local time conversion and a spatial mean. Neither the European
Commission nor ECMWF is responsible for uses of the information.
The optional download uses the public endpoint for non-commercial
research. See the `Open-Meteo terms <https://open-meteo.com/en/terms>`_ before making new requests.

Warnings and calendars
----------------------

``data/warnings_2024.csv`` lists 35 timestamped changes in citywide
warning status. Each row gives the event, hazard, colour, action, local
time, issuing authority and the public source that reported the change.
The file records times and classifications only. The six separate
rainstorms have documented start and end times. They do not constitute
a complete census of storms in Shanghai.

Preparation runs from the first typhoon warning to the first orange
typhoon warning, yellow or higher rain warning, or local landfall,
whichever occurs first. With no trigger, Gaemi goes directly from
preparation to recovery. The two local landfalls used in the code are
`Bebinca on 16 September at 07:30 <https://www.shanghai.gov.cn/nw4411/20240917/c3df4f2ac2be4af8973bb0d1155d7baf.html>`_
and `Pulasan on 19 September at 21:45 <https://www.shanghai.gov.cn/nw4411/20240920/8736afef2ec44c51ab49be6d8fd1590a.html>`_.
The analysis rounds a time between clock hours up to the next clock hour.
The impact phase ends at the final relevant clearance. Recovery is
observed for up to 72 hours or until the next event.

``data/calendar_2024.csv`` records 30 holiday dates and eight compensating
working days from the `2024 State Council holiday schedule <https://app.www.gov.cn/govdata/gov/202310/25/508680/article.html>`_.
The common tariff calendar follows `Shanghai notice No. 50 of 2022 <https://www.shanghai.gov.cn/gwk/search/content/e2652e3ab7ee49438d6e82af8880b160>`_.
The morning peak ends at 15:00 in July–September and 11:00 in other
months. It begins at 08:00. The evening peak runs from 18:00 to 21:00.
Critical peaks occur at 12:00–14:00 in July and August and at
19:00–21:00 in January and December. They are part of the peak period.
The station workbook ends the September morning peak at 11:00.
The workbook sensitivity analysis omits A4 and A9, which offer free
charging. The common calendar measures exposure to tariff hours even
where drivers pay no charge.

Interpreting the output
-----------------------

* ``T7`` covers 35 °C to below 37 °C and ``T8`` covers at least 37 °C.
  The omitted band runs from 20 °C to below 25 °C. ``energy`` is kWh,
  ``n`` is the count of effective sessions, ``mean`` is kWh per effective
  session and ``duration`` is mean connection time in minutes.
* In ``event_deviations.csv``, ``d`` is observed activity divided by
  expected activity minus one. ``lo`` and ``hi`` bound the central 95%
  of deviations in comparable clean windows. A blank recovery time means
  that the return criterion was unconfirmed within follow-up. A value of
  zero means that the first qualifying sequence began at clearance.
* A tariff change requires at least 30 feasible sessions and positive
  reference energy for the station and phase. ``eligible`` marks each
  comparison. In ``heat_bounds.csv``, ``draws`` includes rejected bootstrap
  draws. Each interval uses 999 estimable draws.
* The `MIT licence <LICENSE>`_ applies to the code and accompanying text.
  Source providers' terms continue to govern the data. The warning and
  holiday files are compilations of public facts with source references.
  No source articles, proprietary solvers or font files are included.
