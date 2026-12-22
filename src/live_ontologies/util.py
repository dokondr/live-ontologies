import pandas as pd

def find_new_rows(df1, df2):
    """ Compare df1 and df2 and return new rows in df2.
    """
    new_rows = (
        df2.merge(df1.drop_duplicates(), how="left", indicator=True)
           .query("_merge == 'left_only'")
           .drop(columns="_merge")
           .reset_index(drop=True)
    )

    return new_rows

def dataframes_identical(df1, df2):
    """ Find identity of two Pandas data frames. 
    Frames considered to be identical in case they have the same number of the same records. 
    Order of the record fields must be the same, while records order in the frames may be different.
    """
    # Same columns, in the same order
    if not df1.columns.equals(df2.columns):
        return False

    # Same number of rows
    if len(df1) != len(df2):
        return False

    # Sort rows by all columns, then compare
    a = df1.sort_values(by=df1.columns.tolist()).reset_index(drop=True)
    b = df2.sort_values(by=df2.columns.tolist()).reset_index(drop=True)

    return a.equals(b)