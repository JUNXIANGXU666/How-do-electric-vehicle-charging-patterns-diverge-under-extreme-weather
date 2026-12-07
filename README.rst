How do electric vehicle charging patterns diverge under extreme weather?
=========================================================================

A hot day can bring more vehicles to a charging station or increase the energy
delivered during each visit. The distinction matters when operators decide
whether to provide more bays or allow more time between services. This study
compares taxi stations, bus depots, residential chargers, battery-swapping
stations and heavy-duty truck stations in Shanghai in 2024.

The code rebuilds the station samples, estimates daily heat responses, follows
charging through four typhoons and six separate rainstorms, and calculates
bounds on the share of energy delivered during tariff periods. It produces
the numerical results behind ten tables and draws eleven figures, including
the two appendix figures.

Run the study
-------------

Use **64-bit Python 3.11**. Download the repository and open a terminal in
the directory containing ``reproduce.py``. Create an isolated environment.

On Windows, run these commands in PowerShell::

    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe reproduce.py

On macOS or Linux, run::

    python3.11 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python reproduce.py

The first run downloads two public workbooks from `MP-EVData version 3 <https://doi.org/10.6084/m9.figshare.29882366.v3>`_
(about 20 MB in total). The program verifies their SHA-256 checksums before
opening them. No registration, API key or commercial solver is needed for
the main analysis. All processing takes place on the local computer.

For an offline run after installing the packages, put ``charging session.xlsx``
and ``price.xlsx`` from version 3 in ``work/source/``. Add ``--offline`` to the
command that runs ``reproduce.py``. The program stops if a workbook or a
distributed input fails verification.

A successful run ends with **All checks passed**. The last two stages
independently re-estimate selected models and check the sample counts,
predictions, main contrasts, output dimensions and figure files. A repeat
run replaces the corresponding outputs.

Reading the results
-------------------

Open ``results/tables/`` for numerical estimates in CSV format and
``results/figures/`` for the numbered PDF figures. The tables store one
observation or estimate per row. The article groups and rounds those rows
for presentation. The intermediate panels and verification report are in
``work/derived/``.

.. list-table:: Where to find each result
   :header-rows: 1
   :widths: 28 31 41

   * - Study question
     - Article
     - Files in ``results/tables/``
   * - Which records enter the study?
     - Tables 1, A.1, A.2 and B.1. Figures 1–3.
     - ``1.csv``, ``A1.csv``, ``A2.csv`` and ``B1.csv``
   * - Do more sessions or larger charges explain the increase?
     - Tables 2, C.1 and C.2. Figures 5 and 6.
     - ``2.csv``, ``C1.csv``, ``C2.csv``, ``Wald.csv`` and ``type_means.csv``
   * - When does charging change and how long does recovery take?
     - Tables 3 and C.3. Figures 7, 8, C.1 and C.2.
     - ``event_deviations.csv``, ``3.csv``, ``recovery.csv``, ``rain.csv``, ``gaps.csv`` and ``C3.csv``
   * - How much energy could fall in peak hours?
     - Table C.4. Figures 4 and 9.
     - ``heat_bounds.csv``, ``event_bounds.csv``, ``phase_bounds.csv``, ``reference_bounds.csv`` and ``C4.csv``

Three checks against the article
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Heat.** In ``2.csv``, select A4, ``mean`` and ``T8``. Relative to
   20–25 °C, energy per session at this bus depot rose by 17.0% on days
   reaching at least 37 °C. Multiply the coefficient by 100 for log points
   or use ``100 * expm1(b)`` for a percentage change. The log coefficients
   for session count and mean energy sum to the daily energy coefficient.
2. **Warnings.** In ``event_deviations.csv``, select Kong-rey, Impact and
   energy. The bus depots delivered 28.4% more than expected and truck
   station A9 delivered 39.3% less. For Bebinca, the taxi preparation
   estimate in ``C3.csv`` is 20.8%. The row labelled ``Bebinca eve`` gives
   24.4% after the model excludes the four comparison windows.
3. **Tariff periods.** In ``phase_bounds.csv``, the feasible change for A4
   in the peak share during preparation runs from −0.546 to −0.135
   percentage points. Multiply the stored fractions by 100. Columns ``L``
   and ``U`` give the feasible endpoints. Column ``C`` assumes constant
   charging power during each connection. Sampling intervals appear
   separately in ``heat_bounds.csv``.

The findings apply to the observed stations. The records measure delivered
energy. They cannot identify unmet demand, a causal effect of warnings or
the coincident peak of the electricity network.

Additional checks
-----------------

* To check the weather inputs against the source archives, run
  ``python analysis/weather_sources.py`` with the same environment.
  This optional step reads NOAA, Iowa Environmental Mesonet and Open-Meteo
  data and reports differences without overwriting the study inputs.
* To verify the analytic energy bounds with IBM ILOG CPLEX, run
  ``python reproduce.py --cplex`` in an environment with the CPLEX Python
  interface and a licence for models with up to 20,000 variables and
  10,000 constraints. The study used CPLEX 22.2.0.0. The program checks
  all 36 optimisation runs and records their status and maximum absolute
  error in ``results/tables/CPLEX.csv``. The solver and its licence are
  obtained separately.
* The numerical routines run on one thread. The analysis uses fixed seeds
  for 999 within-month permutations, 1,000 rainstorm bootstrap samples and
  999 estimable seven-day block bootstrap samples per station. Figures use
  Arial where available, followed by Liberation Sans and DejaVu Sans.

Data acknowledgement and licence
---------------------------------

The author thanks **Shanghai Jiao Tong University**, the MP-EVData team
and their collaborators for sharing the measured charging records and
tariff schedules. Please cite `Liu et al. (2026), Scientific Data, 13, 924 <https://doi.org/10.1038/s41597-026-07273-5>`_
and the `versioned data release <https://doi.org/10.6084/m9.figshare.29882366.v3>`_ when reusing the data.

The `MIT licence <LICENSE>`_ covers the original code and documentation.
The source datasets retain their own terms. The `data guide <DATA.rst>`_
gives the input definitions, weather attribution, calendar sources,
exclusions and units.
