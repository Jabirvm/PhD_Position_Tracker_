# PhD_Position_Tracker

An automated daily tracker for astronomy, astrophysics, cosmology, and related research opportunities (**PhD / Doctoral, Research & Project Assistants, Research Associates, JRF, Research Scientists, and Postdoctoral Fellows**), starting with the **22 sources** across **Section A (18 portals)** and **Section B (4 European research programme portals)**.

## Deadline Color Coding in Daily Excel Reports (`Daily_Updates/YYYY-MM-DD.xlsx`)

Each daily run generates a color-coded `.xlsx` workbook alongside `Daily_Updates/YYYY-MM-DD.txt` (with **New Positions** and **All Positions** sheets) and normalizes parseable deadlines to `YYYY-MM-DD`:

- **Red:** Deadline has already passed (`< today`).
- **Yellow:** Deadline is approaching within `0` to `14` days (`deadline_yellow_days` in `config.json`).
- **Green:** Deadline is more than `14` days away.
- **Uncolored (`Not specified`):** No deadline listed on the source page.
