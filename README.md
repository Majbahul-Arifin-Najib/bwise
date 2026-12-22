# buildwise_moureen

# BuildWise

React + Tailwind CSS (Vite) front end, Flask API, PostgreSQL database.

## Run it on your computer (Windows)

**1. Install these once**, if you do not have them:

| Program | Notes |
|---|---|
| [Python 3.10 or newer](https://www.python.org/downloads/) | Tick "Add python.exe to PATH" in the installer |
| [Node.js LTS](https://nodejs.org/) | Default options |
| [PostgreSQL](https://www.postgresql.org/download/) | Remember the password you choose for the `postgres` user |

**2. Double-click `setup.bat`.** It needs the internet and takes a few minutes. It asks for your
PostgreSQL password (or a full `postgresql://` address), and for a password of your choice for the
sample accounts. If you press Enter at the PostgreSQL question, it uses a SQLite file instead. A computer
already set up with SQLite is asked again each time, so it can move to PostgreSQL.

**3. Double-click `start.bat`** each time you want to use the app. It opens http://localhost:5173.
Keep its window open, and press Ctrl+C in it to stop.

If Windows warns about the files, choose "More info" and then "Run anyway".
On Mac or Linux, use `python3 tools/setup.py` and `python3 tools/start.py`.

### Sample logins

All use the password chosen during setup.

| Email | Account |
|---|---|
| `rahman@buildwise.example` | Construction firm with a project and an estimation |
| `nusrat@buildwise.example` | Individual with no projects |
| `karim@buildwise.example` | Raw material seller with products and an offer waiting for Rahman |
| `uttara@buildwise.example` | Raw material seller who sells some of the same products, for price comparison |
| `banani@buildwise.example` | Sanitaryware seller |

To try messaging or offers, log in as Rahman in one browser and as Karim in a private window.

If you set up the app before the Uttara and Banani accounts existed, run `setup.bat` again to add them.
Setup also adds a few sample seller reviews for the best sellers page, if there are no reviews yet.

### AI features (Claude)

Both AI features, the budget suggestion and the 3D design suggestion, use Claude through the Anthropic API.
Everything else works without it. Create an API key in the [Claude Console](https://platform.claude.com)
under **API Keys** and add it to `backend/.env`:

```env
ANTHROPIC_API_KEY=your-claude-api-key
```

Then restart the app. Keep the key in `backend/.env`; never put it in frontend code or commit it. Each
suggestion is a request billed to the Anthropic account that owns the key. The request code is in
`backend/app/claude.py`.

### AI budget suggestions

The budget suggestion page asks Claude (`claude-haiku-5-5`, fast and inexpensive; set `CLAUDE_ADVICE_MODEL` to
change it) to explain the expected cost that BuildWise calculated. It sends estimation items, quantities,
marketplace prices and seller names to Anthropic.

### AI 3D design suggestion

Open a project and choose **AI 3D Design**. Fill in the brief (plot size, floors, flats, bedrooms, parking and
extras) and choose **Suggest a design**. Claude suggests where the rooms, doors and windows go; BuildWise checks
the layout, sends hard mistakes back to Claude to fix (at most twice), and works out the walls, clear sizes,
furniture and material quantities itself. Everything else in the app works without AI. It uses the same
`ANTHROPIC_API_KEY` as the budget suggestions, with `claude-sonnet-5-5` (set `CLAUDE_DESIGN_MODEL` to change it).

Each suggestion makes one Claude request, plus up to two more when mistakes are sent back to be fixed. It sends
the brief, including the notes you type, to Anthropic. It can take a few minutes; all the requests for one
suggestion share a 270-second limit, so it ends before Vercel's 300-second limit stops it.

The layout is a concept, not a structural design. Have an architect and an engineer check it before building.

**Opening the plan in AutoCAD:** on the design page, choose **Download DXF for AutoCAD** for the floor shown.
Open the `.dxf` file in AutoCAD with File > Open (set the file type to DXF), or in the free
[DWG TrueView](https://www.autodesk.com/viewers). The drawing is in feet, on the layers `A-WALL`, `A-DOOR`,
`A-GLAZ`, `A-FURN`, `A-AREA` and `A-DIMS`. **Download PDF** prints only the plan; choose "Save as PDF" as the printer.

### If something goes wrong

| Problem | Fix |
|---|---|
| "Cannot connect to PostgreSQL" | Check that PostgreSQL is running and the password is right, then run `setup.bat` again |
| You typed the wrong database details earlier | Delete `backend/.env` and run `setup.bat` again |
| "Port is already in use" | The app is already open in another window, or another program uses port 5000 or 5173 |
| Pages fail after getting newer code | Run `setup.bat` again |

## Put it online for free (Vercel + Neon)

The React site and the Flask API deploy together on Vercel's free Hobby plan (for personal,
non-commercial projects). The database is Neon's free PostgreSQL. `vercel.json` sets this up with Vercel
Services: the site is one service, and the Flask API in `backend/` (started from `backend/wsgi.py`)
is another that gets every request under `/api/`.

**1. Database on Neon.** Sign up at https://neon.com (free, no card) and create a project. On its
dashboard choose **Connect**, turn on **Connection pooling**, and copy the `postgresql://...` address.

**2. Fill the Neon database once**, from this folder on your computer (setup must have run before):

```bash
python3 tools/fill_online_db.py
```

It asks for the Neon address and a password for the sample accounts, without showing them, then creates
the tables and adds the sample data and reviews. It is safe to run again.

Do not run `import-sqlite` for the online site: `buildwise.db` has real sellers' phone numbers and emails.

**3. Site on Vercel.** Sign in at https://vercel.com with GitHub, choose **Add New → Project** and import
this repository. Leave the build settings as they are (`vercel.json` sets them). Under **Environment
Variables** add:

| Name | Value |
|---|---|
| `DATABASE_URL` | The Neon address from step 1 |
| `SECRET_KEY` | A new random value: `python3 -c "import secrets; print(secrets.token_hex(32))"` |
| `COOKIE_SECURE` | `1` |
| `ANTHROPIC_API_KEY` | Your Claude API key, for AI budget suggestions and the AI 3D design |

Choose **Deploy**. Every push to `main` deploys again. Log in with the sample accounts and the password
from step 2.

## What is in each folder

| Folder | What is in it |
|---|---|
| `src/` | React app |
| `backend/` | Flask API, database models and tests |
| `shared/options.json` | Lists used by both, such as districts and categories |
| `tools/` | The setup and start scripts |
| `buildwise.db` | Original SQLite data, copied into PostgreSQL by setup. Contains sellers' phone numbers and emails, so do not publish it |

## Features

| # | Feature | Where |
|---|---|---|
| 1.1 | Create, view, update and close projects | Projects |
| 1.2 | Enter and save a material estimation in an editable spreadsheet | Project → Import estimation |
| 2.1 | Add, update and remove products | My Products (sellers) |
| 2.2 | Search, filter and sort the marketplace, and compare a product's price across sellers | Marketplace |
| 3.1 | Expected material cost | Project → Expected cost |
| 3.2 | Messaging | Messages |
| 3.3 | AI budget suggestion | Project → AI budget suggestion |
| 3.4 | Price offers, counter offers and orders | Requirements and Orders (sellers), Project → Offers & orders |
| 3.7 | AI 3D design suggestion: brief, checked layout, 3D model, CAD plan, DXF and PDF download, material quantities | Project → AI 3D Design |
| 1.3 | Publish material requirements with your own items, delivery area and needed-by date; edit or delete them until a seller sends an offer, then close them. Sellers filter open requirements by area and sort them by distance | Project → Material requirements, Requirements |
| 2.3 | Nearby sellers on a map, within a chosen distance of a project site, your shop or an area; sellers can pin their shop's exact location | Nearby Sellers |
| 3.5 | Dashboards: budgets against expected cost, offers and orders for managers; matching requirements, offers, monthly sales and rating for sellers | Dashboard |
| 3.6 | Star reviews of sellers by project managers, and the best seller of each kind | Seller page → Reviews, Best sellers |

Member-3's features (1.3, 2.3, 3.5, 3.6) were brought in from [Tabeeb1/Buildwise](https://github.com/Tabeeb1/Buildwise)
and rebuilt on this app's login, database and offers. Their code is in `backend/app/requirements.py`, `nearby.py`,
`locations.py`, `reviews.py` and `dashboards.py`, and in `src/pages/DashboardPage.jsx`, `ProjectRequirementsPage.jsx`,
`MyRequirementsPage.jsx`, `NearbySellersPage.jsx` and `BestSellersPage.jsx`, with `src/components/RequirementForm.jsx`,
`SellersMap.jsx`, `SellerReviews.jsx` and `Stars.jsx`. The map uses OpenStreetMap, so it needs the internet.

The design code (3.7) is in `backend/app/designs_.py` (API), `design_ai_.py` (the Claude request), `design_geometry_.py`
(walls, sizes, checks and quantities, no AI) and `design_dxf_.py` (the AutoCAD file), and in
`src/pages/DesignPage_.jsx`, `src/components/DesignViewer3D_.jsx` and `src/components/FloorPlanCad_.jsx`.
Member-1's own files (the 3D design feature) end in an underscore, such as `DesignPage_.jsx`, so they are easy to tell apart.

## How requirements and offers fit together

Price offers (3.4, Member-2) are sent against requirements (1.3, Member-3). To keep offers working:

- **Use the existing `requirements` and `requirement_items` tables.** Offers read `requirements.status`
  (`'open'` or `'closed'`) and each item's `category` (`'raw_material'` or `'sanitaryware'`).
  Sellers can send offers only while a requirement is `'open'`.
- **Close requirements, do not delete them.** The database refuses to delete a requirement that has
  offers, because its orders are sales history for dashboards (3.5) and best sellers (3.6).
- **If you rewrite `GET /api/requirements` or the Open Requirements page**, keep each item's `id`, the
  `myOffer` field, and the Send Offer button, which links to `/requirements/<id>/offer`.
- **Data you can use:** `offers` (status, total, seller, created_at) and `orders` (status, total,
  created_at, completed_at). An order's total is the agreed amount, including an accepted counter offer.
  Completed orders are those with status `'completed'`.
- **New columns on existing tables:** `flask init-db` (run by `setup.bat`) creates missing tables and adds
  missing optional columns, such as `requirements.needed_by`. A new required column still needs everyone to
  recreate their database.
- Run `backend/tests` before pushing. `test_member2.py` and `test_member3.py` fail if offers stop working
  with requirements.

## Tests

The tests erase the database they use, so they need a separate one whose name ends in `_test`.

```powershell
cd backend
$env:TEST_DATABASE_URL = "postgresql://postgres:YOUR_PASSWORD@localhost:5432/bwise_test"
.venv\Scripts\python -m pytest
```
