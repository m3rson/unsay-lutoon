# Unsay Lutuon?
AI Powered Filipino Recipe Generator from Available Home Ingredients
(Web Development + AI | Python, Streamlit, Google Gemini API, Supabase)

## Project structure
```
app.py                 main Streamlit page and flow
config.py              reads secrets (Streamlit Secrets, then .env)
services/gemini.py     all Gemini calls, retry once, JSON validation
services/models.py     Pydantic schemas for AI output
services/safety.py     removes any recipe that contains a declared allergen
services/samples.py    backup recipes if the AI is down
prompts/templates.py   all prompts (allergy, equipment, food safety, language rules)
db/supabase_client.py  auth, saved recipes, history, shared cache
ui/                    translations (English/Tagalog/Cebuano), CSS, components
schema.sql             Supabase tables and security rules
tests/test_app.py      automated tests (fake AI and database)
```

## Setup
1. `pip install -r requirements.txt`
2. Get a free API key at https://aistudio.google.com and choose a free Flash model.
3. Create a free project at https://supabase.com. In **SQL Editor**, paste and run `schema.sql`.
   In **Authentication > Providers > Email**, turn OFF "Confirm email" for easy demo accounts.
   Copy the Project URL and the **Publishable key** (Settings > API Keys; if none exists click
   "Create new API Keys". An older project may show a legacy `anon` key, which also works).
   Never use the secret or `service_role` key.
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in the 4 values
   (or copy `.env.example` to `.env`).
5. `streamlit run app.py`

Without the Supabase values the app still works, but without accounts and caching.

## Deploy (Streamlit Community Cloud)
Push to GitHub (secrets.toml and .env are git-ignored), create the app on share.streamlit.io
with main file `app.py`, and paste the same 4 values into the app's Secrets settings.

## User guide
1. Choose or type ingredients (or upload a fridge photo), then set time, servings, diet,
   allergies and equipment. Press **Generate recipes**.
2. Open a recipe. Use **Change this recipe** (for example "for 6 people") or **Ask a question**.
3. Sign up / log in on the **Account** tab to save recipes (**Saved**) and revisit searches (**History**).
4. Switch language at the top: the whole interface and the recipes change.

## Built in safeguards
- Allergy rule in the prompt, plus a second check in code that removes unsafe recipes.
- One AI request every 5 seconds per visitor (change with `AI_COOLDOWN_SECONDS`) to protect the free quota.
- Recipes are cached in Supabase, so repeated searches do not use the AI.
- One retry on rate limit or invalid JSON, then backup sample recipes.
- Expired logins are refreshed automatically once.
- Recipes can be downloaded as a text file.

## Tests
`python tests/test_app.py`  (or `python -m pytest tests -q`)

## Libraries and AI models
Streamlit, google-genai, Pydantic, supabase-py, python-dotenv, Pillow.
AI: Google Gemini (Flash-Lite model from Google AI Studio, free tier).
