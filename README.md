# Signs of Growth: Commercial Sign Permit Trends in Mesa, AZ

AIM 111 final project by Jake Banks. A 3-page Streamlit app that uses the City of Mesa's public building permit data to show when and where sign work happens, and how long sign permits take to close.

**Live app:** _add your Streamlit URL here after deploying_

## Pages
| Page | What it shows |
|---|---|
| Overview & Trends | KPI cards, monthly permit volume, seasonality by month, sign vs. commercial and residential comparison |
| Where Sign Work Happens | Permit map, permits by council district, sign types installed, top sign contractors |
| Permit Timelines | Review and issued-to-final times, histogram, trend by year, comparison by permit type, open permits |

All pages share sidebar filters for issued year, council district and permit type.

## Data
City of Mesa Open Data, [Building Permits (Commercial, Residential and Signs)](https://data.mesaaz.gov/Development-Services/Building-Permits-Commercial-Residential-and-Signs-/dzpk-hxfb), dataset `dzpk-hxfb`. The raw export (157,127 records, 80 columns, pulled Dec 15, 2026) is cleaned by `prepare_data.py` into `data/permits_clean.parquet` (122,778 permits issued 2006 to Dec 14, 2026, 25 columns). The app reads the cleaned file so it loads in seconds.

To refresh the data:
```
python prepare_data.py                 # downloads the latest export from the Mesa portal
python prepare_data.py my_export.csv   # or cleans a CSV you downloaded
```

## Files
| File | Purpose |
|---|---|
| `app.py` | Entry point: sidebar filters and page navigation |
| `common.py` | Shared data loading, filters and colors |
| `pages/` | The three app pages |
| `prepare_data.py` | Cleaning and transformation pipeline |
| `notebooks/signs_of_growth_analysis.ipynb` | Colab notebook: data exploration, cleaning and analysis |
| `data/permits_clean.parquet` | Cleaned data used by the app |

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```

## Deploy to Streamlit Community Cloud
1. Create a new **public** repository on GitHub named `signs-of-growth` (no README, no .gitignore, since this folder already has them).
2. Upload everything in this folder to the repo. Easiest way: on the new repo's page click **uploading an existing file**, then drag in all the files and folders (`app.py`, `common.py`, `prepare_data.py`, `requirements.txt`, `README.md`, `.gitignore`, and the `pages`, `data`, `notebooks` and `.streamlit` folders). Click **Commit changes**.
   - Windows hides files starting with a dot. If `.gitignore` or `.streamlit` don't show up, they're optional, so you can skip them.
3. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, and click **Create app** > **Deploy a public app from GitHub**.
4. Pick the `signs-of-growth` repo, branch `main`, main file path `app.py`. Optionally set a custom URL such as `signs-of-growth-mesa`.
5. Click **Deploy**. The first build takes 2 to 4 minutes.
6. Paste the app URL at the top of this README and in your Canvas submission.

## Open the notebook in Colab
Go to [colab.research.google.com](https://colab.research.google.com), choose **File > Open notebook > GitHub**, paste your repo URL, and pick `notebooks/signs_of_growth_analysis.ipynb`. Run all cells. It downloads the latest data from the Mesa portal automatically.
