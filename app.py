import os
import time
import streamlit as st
import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ── ENV & CONFIG ───────────────────────────────────────────────────────────────
load_dotenv()
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
BASE_URL      = "https://api.themoviedb.org/3"
IMG_BASE_W300 = "https://image.tmdb.org/t/p/w300"
IMG_BASE_W780 = "https://image.tmdb.org/t/p/w780"
IMG_BASE_ORIG = "https://image.tmdb.org/t/p/original"

LANGUAGES = {"English": "en", "Hindi": "hi"}
CONTENT   = {"Movies": "movie", "Series (TV)": "tv"}

# ── ROBUST SESSION ─────────────────────────────────────────────────────────────
@st.cache_resource
def get_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=4, backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"], raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://",  adapter)
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CineMatch/1.0",
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
    })
    return session

# ── API GUARD ──────────────────────────────────────────────────────────────────
def api_get(url: str, params: dict, timeout: int = 15) -> dict | None:
    if not TMDB_API_KEY:
        st.error("⚠️ TMDB_API_KEY not found in .env file.")
        return None
    session = get_session()
    try:
        r = session.get(url, params=params, timeout=timeout)
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", 5))
            st.warning(f"⏳ Rate limit hit. Waiting {wait}s…")
            time.sleep(wait)
            r = session.get(url, params=params, timeout=timeout)
        if r.status_code == 401:
            st.error("🔑 Invalid API key. Check your .env file.")
            return None
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.warning("🌐 Connection error — retrying automatically…")
        return None
    except requests.exceptions.Timeout:
        st.warning("⏱️ Request timed out. Try again.")
        return None
    except requests.exceptions.RequestException as e:
        st.warning(f"🚫 Request failed: {e}")
        return None
    except ValueError:
        st.warning("⚠️ Invalid response from TMDB.")
        return None

# ── TMDB FUNCTIONS ─────────────────────────────────────────────────────────────
def search_titles(query: str, lang_code: str, media_type: str) -> list[dict]:
    data = api_get(
        f"{BASE_URL}/search/{media_type}",
        {"api_key": TMDB_API_KEY, "query": query,
         "language": "en-US",
         "with_original_language": lang_code, "page": 1},
    )
    if not data:
        return []
    results = data.get("results") or []
    filtered = [x for x in results if x.get("original_language") == lang_code]
    return filtered if filtered else results

def get_recommendations(tmdb_id: int, media_type: str, lang_code: str) -> list[dict]:
    data = api_get(
        f"{BASE_URL}/{media_type}/{tmdb_id}/recommendations",
        {"api_key": TMDB_API_KEY, "language": "en-US", "page": 1},
    )
    if not data:
        return []
    results = data.get("results") or []
    filtered = [x for x in results if x.get("original_language") == lang_code]
    return (filtered if len(filtered) >= 3 else results)[:8]

def get_similar(tmdb_id: int, media_type: str, lang_code: str) -> list[dict]:
    data = api_get(
        f"{BASE_URL}/{media_type}/{tmdb_id}/similar",
        {"api_key": TMDB_API_KEY, "language": "en-US", "page": 1},
    )
    if not data:
        return []
    results = data.get("results") or []
    filtered = [x for x in results if x.get("original_language") == lang_code]
    return (filtered or results)[:8]

def get_trending(media_type: str, lang_code: str) -> list[dict]:
    # For English: use trending endpoint
    # For Hindi: use discover endpoint sorted by popularity (trending rarely has enough Hindi)
    if lang_code == "en":
        data = api_get(
            f"{BASE_URL}/trending/{media_type}/week",
            {"api_key": TMDB_API_KEY, "language": "en-US"},
        )
        if not data:
            return []
        results = data.get("results") or []
        filtered = [x for x in results if x.get("original_language") == "en"]
        return (filtered if filtered else results)[:6]
    else:
        # Discover most popular Hindi content
        data = api_get(
            f"{BASE_URL}/discover/{media_type}",
            {
                "api_key": TMDB_API_KEY,
                "language": "en-US",
                "with_original_language": lang_code,
                "sort_by": "popularity.desc",
                "page": 1,
            },
        )
        if not data:
            return []
        return (data.get("results") or [])[:6]


def search_person(query: str) -> list[dict]:
    """Search for actors/directors by name."""
    data = api_get(
        f"{BASE_URL}/search/person",
        {"api_key": TMDB_API_KEY, "query": query, "language": "en-US", "page": 1},
    )
    if not data:
        return []
    return (data.get("results") or [])[:8]

def get_person_credits(person_id: int, media_type: str, lang_code: str) -> list[dict]:
    """Get all movies/series a person was involved in."""
    endpoint = "movie_credits" if media_type == "movie" else "tv_credits"
    data = api_get(
        f"{BASE_URL}/person/{person_id}/{endpoint}",
        {"api_key": TMDB_API_KEY, "language": "en-US"},
    )
    if not data:
        return []
    # Combine cast + crew (deduplicated by id)
    cast = data.get("cast") or []
    crew = data.get("crew") or []
    seen, combined = set(), []
    for item in cast + crew:
        iid = item.get("id")
        if iid and iid not in seen:
            seen.add(iid)
            combined.append(item)
    # Filter by language if set
    if lang_code != "en":
        filtered = [x for x in combined if x.get("original_language") == lang_code]
        combined = filtered if filtered else combined
    # Sort by popularity/vote
    combined.sort(key=lambda x: x.get("popularity") or 0, reverse=True)
    return combined[:20]

# ── UTILS ──────────────────────────────────────────────────────────────────────
def title_of(item: dict, media_type: str) -> str:
    name = item.get("title") if media_type == "movie" else item.get("name")
    return name or item.get("original_title") or item.get("original_name") or "Unknown"

def poster_url(item: dict, size: str = "w300") -> str | None:
    path = item.get("poster_path")
    base = IMG_BASE_W780 if size == "w780" else IMG_BASE_W300
    return f"{base}{path}" if path else None

def backdrop_url(item: dict) -> str | None:
    path = item.get("backdrop_path")
    return f"{IMG_BASE_ORIG}{path}" if path else None

def safe_year(item: dict) -> str:
    raw = item.get("release_date") or item.get("first_air_date") or ""
    return raw[:4] if raw else "N/A"

def rating_stars(vote: float) -> str:
    vote = max(0.0, min(float(vote or 0), 10.0))
    stars = round(vote / 2)
    return "⭐" * stars + "☆" * (5 - stars)

def render_card(item: dict, media_type: str, key: str) -> bool:
    """Renders a movie card with a 'Similar to this' button. Returns True if clicked."""
    t      = title_of(item, media_type)
    p      = poster_url(item)
    yr     = safe_year(item)
    v      = item.get("vote_average") or 0
    t_safe = t.replace('"', "&quot;")
    img_html = (
        f'<img src="{p}" alt="{t_safe}" loading="lazy">'
        if p else
        f'<div style="height:200px;background:#111;display:flex;align-items:center;'
        f'justify-content:center;color:#555;font-size:2.5rem;">🎬</div>'
    )
    st.markdown(f"""
    <div class="card">
        {img_html}
        <div class="card-body">
            <div class="card-title">{t}</div>
            <div class="card-meta">{yr}</div>
            <div class="card-rating">{rating_stars(v)} {v:.1f}</div>
        </div>
    </div>""", unsafe_allow_html=True)
    return st.button("🔍 Similar to this", key=key, use_container_width=True)

def load_recs(item: dict, media_type: str, lang_code: str) -> list[dict]:
    tmdb_id = item.get("id")
    recs = get_recommendations(tmdb_id, media_type, lang_code)
    if len(recs) < 3:
        recs = get_similar(tmdb_id, media_type, lang_code)
    return recs

# ── PAGE CONFIG ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CineMatch — Movie & Series Recommender",
    page_icon="🎬",
    layout="wide",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@400;500;700&display=swap');

html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

.hero-title {
    font-family: 'Bebas Neue', sans-serif;
    font-size: 3.5rem;
    letter-spacing: 3px;
    background: linear-gradient(135deg, #f5a623, #e84393, #7b2ff7);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0;
}
.hero-sub { color: #aaa; font-size: 1rem; margin-top: -6px; margin-bottom: 1.5rem; }

/* ── SELECTED TITLE HERO ── */
.selected-hero {
    position: relative;
    border-radius: 20px;
    overflow: hidden;
    margin: 1.5rem 0;
    background: #0d0d1a;
    border: 1px solid #2a2a4a;
    box-shadow: 0 8px 40px rgba(0,0,0,.6);
}
.selected-hero-backdrop {
    position: absolute;
    inset: 0;
    background-size: cover;
    background-position: center top;
    opacity: 0.15;
    filter: blur(3px);
    transform: scale(1.05);
}
.selected-hero-content {
    position: relative;
    display: flex;
    gap: 2.5rem;
    padding: 2.5rem;
    align-items: flex-start;
}
.selected-hero-poster {
    flex-shrink: 0;
    width: 210px;
    border-radius: 14px;
    box-shadow: 0 20px 60px rgba(0,0,0,.9);
    border: 3px solid rgba(245,166,35,.5);
}
.selected-hero-poster-placeholder {
    width: 210px; height: 315px;
    background: #1a1a2e;
    border-radius: 14px;
    display: flex; align-items: center; justify-content: center;
    font-size: 3.5rem; flex-shrink: 0;
    border: 3px solid rgba(245,166,35,.3);
}
.selected-hero-info { flex: 1; padding-top: 0.3rem; }
.selected-hero-badge {
    display: inline-block;
    background: linear-gradient(135deg, #f5a623, #e84393);
    color: white; font-size: .7rem; font-weight: 700;
    padding: 4px 12px; border-radius: 20px;
    margin-bottom: 0.9rem; letter-spacing: 1.5px; text-transform: uppercase;
}
.selected-hero-title {
    font-family: 'Bebas Neue', sans-serif;
    font-size: 3.2rem; letter-spacing: 2px;
    color: #ffffff; line-height: 1.0;
    margin-bottom: 0.5rem;
    text-shadow: 0 2px 30px rgba(0,0,0,.95);
}
.selected-hero-year {
    font-size: 1rem; color: #f5a623;
    font-weight: 700; margin-bottom: 0.5rem; letter-spacing: 1px;
}
.selected-hero-rating {
    font-size: 1rem; margin-bottom: 1.2rem; color: #ddd;
}
.selected-hero-overview {
    font-size: .95rem; color: #bbb; line-height: 1.8; max-width: 680px;
}

/* ── CARDS ── */
.card {
    border-radius: 12px 12px 0 0;
    overflow: hidden;
    background: #1a1a2e;
    border: 1px solid #2a2a4a;
    border-bottom: none;
    transition: transform .2s, box-shadow .2s;
    margin-bottom: 0;
}
.card:hover { transform: translateY(-3px); box-shadow: 0 10px 28px rgba(245,166,35,.2); }
.card img { width: 100%; display: block; }
.card-body { padding: 10px 12px 12px; }
.card-title { font-size: .88rem; font-weight: 700; color: #f0f0f0; margin: 0 0 3px; line-height: 1.3; }
.card-meta  { font-size: .73rem; color: #888; }
.card-rating{ font-size: .76rem; margin-top: 3px; }

/* Similar button — flush with card bottom */
div[data-testid="stButton"] > button {
    background: #12122a;
    color: #f5a623;
    font-weight: 600;
    border: 1px solid #2a2a4a;
    border-top: none;
    border-radius: 0 0 12px 12px;
    padding: 0.38rem 1rem;
    font-size: .8rem;
    width: 100%;
    transition: background .18s, color .18s;
    margin-top: 0 !important;
}
div[data-testid="stButton"] > button:hover {
    background: linear-gradient(135deg, #f5a623, #e84393);
    color: white; border-color: transparent;
}

/* Primary "Get Recommendations" button */
div[data-testid="stButton"] > button[kind="primary"] {
    background: linear-gradient(135deg, #f5a623, #e84393) !important;
    color: white !important; border: none !important;
    border-radius: 8px !important;
    font-size: 1rem !important; padding: 0.5rem 1.6rem !important;
}

.breadcrumb {
    font-size: .82rem; color: #777;
    margin-bottom: 0.4rem;
    padding: 6px 0;
}
.breadcrumb .crumb-active { color: #f5a623; font-weight: 700; }

.section-header {
    font-family: 'Bebas Neue', sans-serif;
    font-size: 1.6rem; letter-spacing: 2px;
    color: #f5a623;
    border-left: 4px solid #e84393;
    padding-left: 10px;
    margin: 1.4rem 0 .8rem;
}


/* ── PERSON CARD ── */
.person-card {
    border-radius: 12px; overflow: hidden;
    background: #1a1a2e; border: 1px solid #2a2a4a;
    text-align: center; padding-bottom: 12px;
    transition: transform .2s, box-shadow .2s;
}
.person-card:hover { transform: translateY(-4px); box-shadow: 0 12px 30px rgba(245,166,35,.25); }
.person-card img { width: 100%; border-radius: 12px 12px 0 0; display: block; }
.person-card-placeholder {
    height: 180px; background: #111;
    display: flex; align-items: center; justify-content: center;
    font-size: 3rem; color: #555;
}
.person-card-name { font-size: .9rem; font-weight: 700; color: #f0f0f0; margin: 8px 8px 2px; }
.person-card-role { font-size: .75rem; color: #f5a623; margin: 0 8px; }
.person-card-known { font-size: .72rem; color: #666; margin: 2px 8px 0; }

/* ── SEARCH MODE TABS ── */
.mode-hint { font-size: .82rem; color: #888; margin-bottom: .5rem; }

.api-warn {
    background: #2a1a00; border: 1px solid #f5a623;
    border-radius: 8px; padding: 12px 16px;
    color: #f5a623; font-size: .9rem; margin-bottom: 1rem;
}
</style>
""", unsafe_allow_html=True)

# ── API KEY CHECK ──────────────────────────────────────────────────────────────
if not TMDB_API_KEY:
    st.markdown("""
    <div class="api-warn">
    ⚠️ <strong>TMDB_API_KEY missing!</strong><br>
    Create a <code>.env</code> file in the same folder with:<br>
    <code>TMDB_API_KEY=your_actual_key_here</code><br>
    Get a free key at <a href="https://www.themoviedb.org/settings/api" target="_blank">themoviedb.org/settings/api</a>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ── SESSION STATE ──────────────────────────────────────────────────────────────
for key, default in [
    ("active_item", None),
    ("active_media_type", "movie"),
    ("active_lang", "en"),
    ("recs", []),
    ("history", []),
    ("search_mode", "title"),
    ("person_filmography", []),
    ("selected_person", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# ── HEADER ─────────────────────────────────────────────────────────────────────
st.markdown('<div class="hero-title">🎬 CineMatch</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Real-time recommendations · Hindi & English · Movies & Series</div>', unsafe_allow_html=True)

# ── CONTROLS ───────────────────────────────────────────────────────────────────
col_lang, col_type, col_mode = st.columns([1, 1, 2])
with col_lang:
    lang_label = st.selectbox("🌐 Language", list(LANGUAGES.keys()))
with col_type:
    content_label = st.selectbox("🎭 Content Type", list(CONTENT.keys()))
with col_mode:
    search_mode = st.radio(
        "🔎 Search by",
        ["🎬 Title", "🎭 Actor / Director"],
        horizontal=True,
    )

lang_code  = LANGUAGES[lang_label]
media_type = CONTENT[content_label]

# ── SEARCH BY TITLE ────────────────────────────────────────────────────────────
if search_mode == "🎬 Title":
    query = st.text_input(
        "🔍 Search a title you love",
        placeholder="e.g. Baahubali, Inception, Sacred Games…",
    )
    if query.strip():
        with st.spinner(""):
            results = search_titles(query.strip(), lang_code, media_type)

        if not results:
            st.warning("No results found. Try a different title, language, or content type.")
        else:
            def suggestion_label(item):
                t  = title_of(item, media_type)
                yr = safe_year(item)
                v  = item.get("vote_average") or 0
                return f"{t}  ({yr})  ⭐{v:.1f}"

            suggestion_map, seen_labels = {}, set()
            for r in results[:10]:
                label = suggestion_label(r)
                if label not in seen_labels:
                    seen_labels.add(label)
                    suggestion_map[label] = r

            selected_label = st.selectbox(
                "💡 Suggestions — pick your title",
                list(suggestion_map.keys()),
                help="Results update as you type above",
            )
            selected_item = suggestion_map[selected_label]

            if st.button("✨ Get Recommendations", type="primary"):
                with st.spinner("Fetching recommendations…"):
                    recs = load_recs(selected_item, media_type, lang_code)
                st.session_state.active_item       = selected_item
                st.session_state.active_media_type = media_type
                st.session_state.active_lang       = lang_code
                st.session_state.history           = [selected_item]
                st.session_state.recs              = recs
                st.rerun()

# ── SEARCH BY PERSON ───────────────────────────────────────────────────────────
else:
    person_query = st.text_input(
        "🎭 Search actor, actress or director",
        placeholder="e.g. Shah Rukh Khan, Christopher Nolan, Deepika Padukone…",
    )
    if person_query.strip():
        with st.spinner("Searching…"):
            persons = search_person(person_query.strip())

        if not persons:
            st.warning("No person found. Try a different name.")
        else:
            # Build person selector with role info
            IMG_PERSON = "https://image.tmdb.org/t/p/w185"

            def person_label(p):
                name  = p.get("name", "Unknown")
                known = p.get("known_for_department", "")
                pop   = p.get("popularity") or 0
                return f"{name}  —  {known}  (popularity: {pop:.0f})"

            person_map, seen_p = {}, set()
            for p in persons:
                lbl = person_label(p)
                if lbl not in seen_p:
                    seen_p.add(lbl)
                    person_map[lbl] = p

            selected_person_label = st.selectbox(
                "👤 Pick the person",
                list(person_map.keys()),
            )
            selected_person = person_map[selected_person_label]

            # Show person profile
            pcols = st.columns([1, 5])
            with pcols[0]:
                profile = selected_person.get("profile_path")
                if profile:
                    st.image(f"{IMG_PERSON}{profile}", width=90)
                else:
                    st.markdown("👤", unsafe_allow_html=True)
            with pcols[1]:
                st.markdown(f"**{selected_person.get('name')}**")
                dept = selected_person.get("known_for_department", "N/A")
                pop  = selected_person.get("popularity") or 0
                st.caption(f"Known for: {dept}  ·  Popularity score: {pop:.1f}")

            if st.button("🎬 Show Filmography", type="primary"):
                with st.spinner(f"Loading filmography…"):
                    films = get_person_credits(
                        selected_person["id"], media_type, lang_code
                    )
                st.session_state.selected_person     = selected_person
                st.session_state.person_filmography  = films
                st.session_state.active_media_type   = media_type
                st.session_state.active_lang         = lang_code
                st.rerun()

# ── PERSON FILMOGRAPHY ─────────────────────────────────────────────────────────
if st.session_state.get("selected_person") and search_mode == "🎭 Actor / Director":
    person  = st.session_state.selected_person
    films   = st.session_state.person_filmography
    media_type = st.session_state.active_media_type
    lang_code  = st.session_state.active_lang

    st.markdown(
        f'<div class="section-header">🎭 FILMOGRAPHY — {person.get("name","").upper()}</div>',
        unsafe_allow_html=True,
    )
    if not films:
        st.info("No filmography found for this person in the selected language/type.")
    else:
        st.caption(f"Showing top {min(len(films), 20)} titles sorted by popularity. Click **🔍 Similar to this** to get recommendations.")
        f_cols = st.columns(4)
        for idx, film in enumerate(films[:20]):
            with f_cols[idx % 4]:
                # Show character/job info on card
                char = film.get("character") or film.get("job") or ""
                t    = title_of(film, media_type)
                p    = poster_url(film)
                yr   = safe_year(film)
                v    = film.get("vote_average") or 0
                t_safe = t.replace('"', "&quot;")
                img_html = (
                    f'<img src="{p}" alt="{t_safe}" loading="lazy">'
                    if p else
                    '<div style="height:200px;background:#111;display:flex;align-items:center;justify-content:center;color:#555;font-size:2.5rem;">🎬</div>'
                )
                st.markdown(f"""
                <div class="card">
                    {img_html}
                    <div class="card-body">
                        <div class="card-title">{t}</div>
                        <div class="card-meta">{yr}{(" · " + char[:22]) if char else ""}</div>
                        <div class="card-rating">{rating_stars(v)} {v:.1f}</div>
                    </div>
                </div>""", unsafe_allow_html=True)
                if st.button("🔍 Similar to this", key=f"film_{idx}_{film.get('id')}", use_container_width=True):
                    with st.spinner(f"Finding similar to {t}…"):
                        recs = load_recs(film, media_type, lang_code)
                    st.session_state.active_item       = film
                    st.session_state.active_media_type = media_type
                    st.session_state.active_lang       = lang_code
                    st.session_state.history           = [film]
                    st.session_state.recs              = recs
                    st.session_state.selected_person   = None  # exit person mode
                    st.rerun()

# ── HERO + RECS ────────────────────────────────────────────────────────────────
if st.session_state.active_item:
    item       = st.session_state.active_item
    media_type = st.session_state.active_media_type
    lang_code  = st.session_state.active_lang
    t          = title_of(item, media_type)
    yr         = safe_year(item)
    vote       = item.get("vote_average") or 0
    count      = item.get("vote_count") or 0
    overview   = (item.get("overview") or "").strip()
    p_large    = poster_url(item, size="w780")
    backdrop   = backdrop_url(item)
    content_lbl = "Movies" if media_type == "movie" else "Series"

    # Breadcrumb trail
    if len(st.session_state.history) > 1:
        parts = []
        for i, h in enumerate(st.session_state.history):
            ht = title_of(h, media_type)
            if i == len(st.session_state.history) - 1:
                parts.append(f'<span class="crumb-active">{ht}</span>')
            else:
                parts.append(ht)
        st.markdown(
            f'<div class="breadcrumb">🎬 &nbsp;' + ' &nbsp;›&nbsp; '.join(parts) + '</div>',
            unsafe_allow_html=True,
        )

    # Hero block
    backdrop_style = f'background-image: url("{backdrop}");' if backdrop else "background:#0d0d1a;"
    t_safe = t.replace('"', "&quot;")
    poster_html = (
        f'<img src="{p_large}" class="selected-hero-poster" alt="{t_safe}">'
        if p_large else
        '<div class="selected-hero-poster-placeholder">🎬</div>'
    )
    st.markdown(f"""
    <div class="selected-hero">
        <div class="selected-hero-backdrop" style="{backdrop_style}"></div>
        <div class="selected-hero-content">
            {poster_html}
            <div class="selected-hero-info">
                <div class="selected-hero-badge">Now Viewing · {content_lbl}</div>
                <div class="selected-hero-title">{t}</div>
                <div class="selected-hero-year">📅 {yr}</div>
                <div class="selected-hero-rating">{rating_stars(vote)} &nbsp;{vote:.1f} / 10 &nbsp;·&nbsp; {count:,} votes</div>
                <div class="selected-hero-overview">{(overview[:420] + "…") if len(overview) > 420 else overview or "No overview available."}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Back button
    if len(st.session_state.history) > 1:
        if st.button("← Back"):
            st.session_state.history.pop()
            prev = st.session_state.history[-1]
            st.session_state.active_item = prev
            with st.spinner("Loading…"):
                st.session_state.recs = load_recs(prev, media_type, lang_code)
            st.rerun()

    # Recommendation grid
    recs = st.session_state.recs
    if recs:
        st.markdown('<div class="section-header">YOU MIGHT ALSO LIKE</div>', unsafe_allow_html=True)
        st.caption("Click **🔍 Similar to this** on any card to dive deeper")
        cols = st.columns(4)
        for idx, rec_item in enumerate(recs[:8]):
            with cols[idx % 4]:
                clicked = render_card(rec_item, media_type, key=f"rec_{idx}_{rec_item.get('id')}")
                if clicked:
                    with st.spinner(f"Finding similar to {title_of(rec_item, media_type)}…"):
                        new_recs = load_recs(rec_item, media_type, lang_code)
                    st.session_state.history.append(rec_item)
                    st.session_state.active_item = rec_item
                    st.session_state.recs        = new_recs
                    st.rerun()
    else:
        st.warning("No recommendations found. Try a more popular title.")

# ── TRENDING ───────────────────────────────────────────────────────────────────
st.markdown(
    f'<div class="section-header">🔥 TRENDING {lang_label.upper()} {content_label.upper()} THIS WEEK</div>',
    unsafe_allow_html=True,
)
with st.spinner("Loading trending…"):
    trending = get_trending(media_type, lang_code)

if trending:
    t_cols = st.columns(len(trending))
    for idx, item in enumerate(trending):
        with t_cols[idx]:
            clicked = render_card(item, media_type, key=f"trend_{idx}_{item.get('id')}")
            if clicked:
                with st.spinner("Fetching recommendations…"):
                    recs = load_recs(item, media_type, lang_code)
                st.session_state.active_item       = item
                st.session_state.active_media_type = media_type
                st.session_state.active_lang       = lang_code
                st.session_state.history           = [item]
                st.session_state.recs              = recs
                st.rerun()
else:
    st.info("Could not load trending titles. Check your internet connection.")

# ── FOOTER ─────────────────────────────────────────────────────────────────────
st.markdown("---")
st.caption("Powered by [TMDB API](https://www.themoviedb.org/) · Data updates in real-time · Not affiliated with TMDB")