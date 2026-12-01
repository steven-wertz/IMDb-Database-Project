"""
DB functions for our music database application.  This file implements the
actions of the application for searching, adding, and modifying data.

TODO: complete each function below.  The "docstring" comments at the top of
each function indicate what each function should do.  The search_albums()
function has been started for you (but needs to be modified to implement the
expected behavior).
"""

import login

def search_series(criteria, exact_match):

    # Creating CTE for the series
    query_part_1 = """
    WITH target_series AS (
        SELECT 
            tconst, 
            title, 
            start_year, 
            end_year, 
            rating
        FROM 
            series
        WHERE true 
          AND start_year IS NOT NULL 
          AND rating IS NOT NULL
    """
    args = []
    if 'title' in criteria:
        query_part_1 = query_part_1 + "\n AND LOWER(series.title) LIKE LOWER(%s)"
        args.append(f"%{criteria['title']}%")

    if 'start_year' in criteria:
        query_part_1 = query_part_1 + "\n  AND series.start_year = %s"
        args.append(criteria['start_year'])

    if 'end_year' in criteria:
        query_part_1 = query_part_1 + "\n  AND series.end_year = %s"
        args.append(criteria['end_year'])

    if 'rating' in criteria:
        query_part_1 = query_part_1 + "\n  AND series.rating >= %s"
        args.append(criteria['rating'])

    # Limit by 50 on CTE of the series to not check 100 series episodes
    query_part_2 = """
        ORDER BY title
        LIMIT 50
    )
    SELECT 
        target_series.tconst,
        target_series.title,
        target_series.start_year,
        target_series.end_year,
        (
            SELECT STRING_AGG(genre, ', ') 
            FROM series_genre 
            WHERE series_genre.tconst = target_series.tconst
        ) AS genres,
        target_series.rating,
        COUNT(DISTINCT (season.season_number, episode.episode_number)) AS num_episodes
    FROM 
        target_series 
        LEFT JOIN series_genre ON series_genre.tconst = target_series.tconst
        LEFT JOIN season ON season.series_tconst = target_series.tconst
        LEFT JOIN episode ON episode.parent_tconst = target_series.tconst
    GROUP BY 
        target_series.tconst, 
        target_series.title, 
        target_series.start_year, 
        target_series.end_year, 
        target_series.rating
    ORDER BY 
        target_series.title;
    """
    query = query_part_1 + query_part_2

    # Uncomment to debug!
    #print(query)
    #print(args)

    db = login.db()
    try:
        with db.cursor() as c:
            c.execute(query, args)
            result = c.fetchall()
            return result, None
    except BaseException as e:
        db.rollback()  # necessary whenever there is an error
        return None, str(e)


#tconst is the unique IMDb identifier of the selected series
def retrieve_seasons(tconst):
    
    args = [tconst]

    query = """
    SELECT 
    season.season_number, season.averaged_rating, COUNT(episode.tconst) as episodes
    FROM season
    LEFT JOIN episode ON episode.parent_tconst = season.series_tconst AND episode.season_number = season.season_number

    WHERE season.series_tconst = %s
    GROUP BY season.season_number, season.averaged_rating
    ORDER BY season.season_number
    """
    
    db = login.db()
    try:
        with db.cursor() as c:
            c.execute(query, args)
            result = c.fetchall()
            return result, None
    except BaseException as e:
        db.rollback()
        return None, str(e)
   

    


def search_artists(pattern):
    """
    Search for an artist containing the substring pattern anywhere in the
    artist name.  Searches must be case insensitive.

    This function returns the tuple (rows, error). If the query is successful,
    rows should be an indexable collection (e.g. tuple or array) of rows,
    which should be indexable collections containing artist id and name, and
    error should be None. If an error occurs then rows should be None and error
    should be a string error message. Artists should be returned in alphabetic
    order by name.
    """

    query_part_1 = """
SELECT
    ar.id,
    ar.name
FROM
    artist ar
WHERE true
"""
    query_part_2 = "\n AND LOWER(ar.name) LIKE LOWER(%s)"
    query_part_3 = "\nORDER BY ar.name"
    query = query_part_1 + query_part_2 + query_part_3
    db = login.db()
    try:
        with db.cursor() as c:
            c.execute(query, [f"%{pattern}%"]) # make the pattern match the like in the execution
            result = c.fetchall()
            return result, None
    except BaseException as e:
        db.rollback()  # necessary whenever there is an error
        return None, str(e)


def retrieve_genres():
    """
    Retrieve the list of genres from the genre table in alphabetic order.

    This function returns the tuple (genres, error). If the query is
    successful, genres should be an indexable collection (e.g. tuple or array)
    of strings; error should be None. If an error occurs then genres should be
    None and error should be a string error message.

    NOTE: the result here must be an array of strings, not an array of arrays
    of length one containing strings (as returned by .fetchall()).
    """
    query = "SELECT DISTINCT g.genre FROM genre g ORDER BY g.genre"
    db = login.db()
    try:
        with db.cursor() as c:
            c.execute(query)
            result = c.fetchall()
            # change to list of strings instead of lists in lists
            results = []
            for i in range(len(result)):
                results.append("".join(result[i]))
            return results, None
    except BaseException as e:
        db.rollback()  # necessary whenever there is an error
        return None, str(e)


def add_album(title, year, genres, add_artist=None, artist_id=None, artist_name=None):
    """
    Add a new album (and possibly artist) to the database.  The new album's
    title, release year, and genres are provided by the function parameters.
    If the add_artist parameter is False, then the artist id for the artist
    will be provided.  If add_artist is True, then a new artist's name is
    provided, and this function should add both the artist and the album.
    All operations should be part of one transaction.  On error, the data
    should remain unchanged.

    This function should return None if there is no error adding the album
    (and artist if required), and a string error message otherwise.

    Implementation hint: You may safely assume that artist names are unique
    in the database and that the combination of artist id and title is unique
    in the album table, so you could retrieve the IDs of the newly inserted
    album (and artist, if inserting) using this information. Alternately, you
    could use the RETURNING clause provided by PostgreSQL to get the IDs
    directly.
    """
    db = login.db()
    try:
        with db.cursor() as c:
            # check if an artist needs to be added
            if add_artist:
                insert_query1 = "INSERT INTO artist (name) VALUES (%s) RETURNING id"
                c.execute(insert_query1, [artist_name])
                artist_id = int(c.fetchone()[0]) # get just the id value

            insert_query2 = "INSERT INTO album (title, year, artist_id) VALUES (%s, %s, %s) RETURNING id"
            insert_query3 = "INSERT INTO album_genre (album_id, genre) VALUES (%s, %s)"

            c.execute(insert_query2, [title, year, artist_id])
            album_id = int(c.fetchone()[0]) # get just the id value
            for genre in genres:
                c.execute(insert_query3, [album_id, genre])
            db.commit()
            return None
    except BaseException as e:
        db.rollback()  # necessary whenever there is an error
        return str(e)



def update_album(album_id, title, year, genres):
    """
    Modify an existing album identified by its album ID.  The album's artist
    may not be changed, but anything else may be.  The (possibly updated)
    title, release year, and genres are provided by the function parameters.
    All changes must occur within a single transaction.  On error, the data
    should remain unchanged.

    This function should return None if there is no error updating the album,
    and a string error message otherwise.

    Implementation hint: while you could retrieve the current genres for the
    album and work out which have changed, it is easier (and just as correct)
    to simply delete all existing genres and insert the list provided.
    """

    update_query = """
    UPDATE album 
    SET title = %s, year = %s
    WHERE id = %s """
    delete_query = "DELETE FROM album_genre WHERE album_id = %s"
    insert_query = "INSERT INTO album_genre (album_id, genre) VALUES (%s, %s)"
    db = login.db()
    try:
        with db.cursor() as c:
            c.execute(update_query, [title, year, album_id])
            c.execute(delete_query, [album_id])
            for genre in genres:
                c.execute(insert_query, [album_id, genre])
            db.commit()
            return None
    except BaseException as e:
        db.rollback()  # necessary whenever there is an error
        return str(e)


def delete_album(album_id):
    """
    Delete an existing album identified by its album ID.  The album's artist
    should not be deleted, but any records that depend on the album ID in
    all tables must be deleted.

    This function should return None if there is no error deleting the album,
    and a string error message otherwise.
    """
    delete_query_1 = "DELETE FROM album_genre WHERE album_id = %s"
    delete_query_2 = "DELETE FROM album WHERE id = %s"
    db = login.db()
    try:
        with db.cursor() as c:
            c.execute(delete_query_1, [album_id])
            c.execute(delete_query_2, [album_id])
            db.commit()
            return None
    except BaseException as e:
        db.rollback()  # necessary whenever there is an error
        return str(e)

