# =====================================================================
# I picked the "Article Search" API because it lets you search NYT
# articles by keyword and returns a nice chunk of JSON I can work with.
#
# Docs: https://developer.nytimes.com/docs/articlesearch-product/1/overview
# =====================================================================


# ---------- Step 1: import the libraries we need ---------------------
# `requests`      -- to make HTTP calls to the API.
# `pandas`        -- we're turning the JSON into one of these (a DataFrame).
# `time`          -- so I can pause between calls (NYT rate-limits us).
# `os`            -- to read environment variables.
# `dotenv`        -- loads variables defined in a .env file into os.environ
#                    so I don't have to put my secret API key in the code.
#                    Install it once with:  pip install python-dotenv
import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv


# ---------- Step 2: load the API key from a separate .env file -------
# Instead of hard-coding the API key in this file using an extra .env file to ensure the API key doesn't get committed
# (and also because i didn't manage to make it work :( ), I keep it in a
# separate file called ".env" (uploaded via BrightSpace) that should be next to this script and looks
# like this:
#
#     NYT_API_KEY=my-real-key-goes-here
#
# reads the .env file and puts the values into os.environ for me.

load_dotenv()

API_KEY = os.getenv("NYT_API_KEY")

# Fail fast with a clear message if the key isn't set, rather than getting
# a confusing 401 from the API later on.
if not API_KEY:
    raise RuntimeError(
        "NYT_API_KEY is not set. Create a .env file next to this script "
        "with a line like:  NYT_API_KEY=your-key-here"
    )

# Base URL for the Article Search endpoint.
BASE_URL = "https://api.nytimes.com/svc/search/v2/articlesearch.json"


# ---------- Step 3: write a function that calls the API --------------
def fetch_articles(query, page=0, api_key=API_KEY):
    """
    Ask the NYT Article Search API for one page of results.

    Parameters
    ----------
    query : str
        What we want to search for (e.g. "technology").
    page : int
        Which page of results to fetch. The API returns 10 results
        per page, and `page=0` is the first page.
    api_key : str
        My NYT developer API key.

    Returns
    -------
    dict
        The JSON response, already parsed into a Python dictionary.
    """

    # Parameters get passed in the URL query string. `requests` will
    # put these together for us so we don't have to build the URL by
    # hand.
    params = {
        "q": query,
        "page": page,
        "api-key": api_key,
    }

    # Make the GET request.
    response = requests.get(BASE_URL, params=params)

    # If the request failed (e.g. bad key, rate limit), raise_for_status
    # will throw a helpful error instead of silently returning junk.
    response.raise_for_status()

    # .json() turns the response body into a Python dict.
    return response.json()


# ---------- Step 4: turn the JSON into a pandas DataFrame ------------
def articles_to_dataframe(json_data):
    """
    Pull out the article fields we care about and make a DataFrame.

    The NYT response is nested -- the actual list of articles lives
    under json_data["response"]["docs"].  Each article itself has
    nested dicts (headline, byline, ...) so I use .get() with a default
    of {} to avoid KeyErrors if a field is missing.
    """

    # Grab the list of articles from the response.
    docs = json_data["response"]["docs"]

    # I'll build up a list of flat dictionaries -- one per article --
    # and then hand it to pandas at the end.  This is the simplest
    # approach I know of.
    rows = []
    for doc in docs:
        rows.append({
            "headline":   doc.get("headline", {}).get("main"),
            "byline":     doc.get("byline", {}).get("original"),
            "pub_date":   doc.get("pub_date"),
            "section":    doc.get("section_name"),
            "word_count": doc.get("word_count"),
            "abstract":   doc.get("abstract"),
            "snippet":    doc.get("snippet"),
            "url":        doc.get("web_url"),
        })

    # Build the DataFrame from the list of dicts.
    df = pd.DataFrame(rows)

    # pub_date comes back as a string -- convert it to a real datetime
    # so we can sort / filter by it later.
    df["pub_date"] = pd.to_datetime(df["pub_date"])

    return df


# ---------- Step 5: helper that loops over several pages -----
def fetch_multiple_pages(query, num_pages=1):
    """
    Call fetch_articles() several times and stack the results.
    For this assignment I'm only asking for 1 page, but I wrote this
    so I could scale it up later if I wanted to.
    """
    all_rows = []
    for page in range(num_pages):
        print(f"  fetching page {page + 1} of {num_pages}...")
        data = fetch_articles(query, page=page)
        page_df = articles_to_dataframe(data)
        all_rows.append(page_df)

        # Be polite to the API -- NYT allows ~5 requests/minute on
        # the free tier, so a short sleep keeps us safely under that.
        time.sleep(12)

    # Stick all the pages together into one big DataFrame.
    return pd.concat(all_rows, ignore_index=True)


# ---------- Step 6: actually run the thing ---------------------------
# The `if __name__ == "__main__":` block only runs when the script is
# executed directly (not when it's imported from somewhere else).
if __name__ == "__main__":
    topic = "technology"
    print(f"Searching the NYT Article Search API for '{topic}'...\n")

    # 1 page = 10 articles, which is plenty for the assignment.
    articles_df = fetch_multiple_pages(topic, num_pages=1)

    # Print a quick summary so we can sanity-check what we got.
    print(f"\nGot {len(articles_df)} articles.")
    print("\nColumn dtypes:")
    print(articles_df.dtypes)

    print("\nFirst few headlines:")
    print(articles_df[["pub_date", "section", "headline"]].head(10).to_string(index=False))

    # Save to CSV so I can open it in Excel / share it.
    output_path = "nyt_articles.csv"
    articles_df.to_csv(output_path, index=False)
    print(f"\nSaved the DataFrame to '{output_path}'.")
