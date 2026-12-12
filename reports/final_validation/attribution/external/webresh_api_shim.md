# Legacy Swiss Ephemeris adapter

Use the repository's existing upstream runner. It converts the old rise_trans latitude and longitude arguments to the geopos tuple, preserving the caller's event flags. It unwraps the modern calc_ut pair to the older positional array. The application source and its calendar and astronomical expressions are executed as provided by the pinned commit.
