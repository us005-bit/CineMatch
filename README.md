# 🎬 CineMatch -- Movie & Series Recommender

CineMatch is a **real-time movie and TV series recommendation web app**
built with **Streamlit** and powered by the **TMDB API**.

It allows users to discover movies and series based on titles, actors,
or directors, and explore trending content with posters, ratings, and
recommendations.

------------------------------------------------------------------------

## 🚀 Features

### 🔍 Smart Search

-   Search movies or series by **title**
-   Search by **actor / director**
-   Instant suggestions with ratings and year

### 🎥 Personalized Recommendations

-   Get **similar movies or series**
-   Navigate deeper by clicking **"Similar to this"**
-   Explore recommendation chains

### 🌐 Language Support

-   English content
-   Hindi content

### 🎭 Content Types

-   Movies
-   TV Series

### ⭐ Rich UI Experience

-   Posters and backdrops
-   Ratings and vote counts
-   Beautiful card-based layout
-   Trending titles section

------------------------------------------------------------------------

## 🛠️ Tech Stack

-   **Python**
-   **Streamlit**
-   **TMDB API**
-   **Requests**
-   **dotenv**
-   **HTML + CSS (Streamlit custom styling)**

------------------------------------------------------------------------

## 📂 Project Structure

    cinematch/
    │
    ├── app.py            # Main Streamlit application
    ├── .env              # TMDB API key
    ├── requirements.txt  # Dependencies
    └── README.md

------------------------------------------------------------------------

## ⚙️ Installation

### 1️⃣ Clone the repository

``` bash
git clone https://github.com/yourusername/cinematch.git
cd cinematch
```

### 2️⃣ Install dependencies

``` bash
pip install -r requirements.txt
```

### 3️⃣ Create `.env` file

Create a `.env` file in the project folder:

    TMDB_API_KEY=your_tmdb_api_key_here

Get a free API key from: https://www.themoviedb.org/settings/api

------------------------------------------------------------------------

## ▶️ Run the App

``` bash
streamlit run app.py
```

The app will open in your browser.

------------------------------------------------------------------------

## 📸 Demo

Features available inside the app:

-   Movie recommendations
-   Actor/Director filmography search
-   Trending movies & series
-   Deep recommendation exploration

------------------------------------------------------------------------

## 🌍 Data Source

All movie and series data is provided by:

**The Movie Database (TMDB) API**

https://www.themoviedb.org/

------------------------------------------------------------------------

## 📌 Future Improvements

-   User watchlist
-   Genre filtering
-   Recommendation history
-   User ratings integration

------------------------------------------------------------------------

## 👨‍💻 Author

**Uddipt Shankar**

If you like this project, consider giving it a ⭐ on GitHub.
