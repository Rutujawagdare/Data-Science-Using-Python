import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

INPUT_CSV = "customer_transactions.csv"
OUTPUT_CSV = "customer_transactions_cleaned.csv"

def load_data(path):
    try:
        return pd.read_csv(path)
    except FileNotFoundError:
        raise FileNotFoundError(f"Input file not found: {path}")

def show_overview(df):
    print("Shape:", df.shape)
    print("\nFirst 5 rows:\n", df.head())
    print("\nInfo:")
    df.info()
    print("\nMissing values per column:\n", df.isnull().sum())

def handle_missing(df, strategy="impute"):
    df = df.copy()
    if strategy == "drop":
        return df.dropna().reset_index(drop=True)
    if strategy == "ffill":
        return df.fillna(method="ffill").fillna(method="bfill")
    # default: impute numeric with mean, categorical with mode
    num_cols = df.select_dtypes(include=[np.number]).columns
    cat_cols = df.select_dtypes(exclude=[np.number]).columns
    for c in num_cols:
        if df[c].isnull().any():
            df[c].fillna(df[c].mean(), inplace=True)
    for c in cat_cols:
        if df[c].isnull().any():
            modes = df[c].mode()
            if not modes.empty:
                df[c].fillna(modes.iloc[0], inplace=True)
            else:
                df[c].fillna("", inplace=True)
    return df

def remove_duplicates(df):
    before = df.duplicated().sum()
    df = df.drop_duplicates().reset_index(drop=True)
    after = df.duplicated().sum()
    print(f"Duplicate rows before: {before}, after: {after}")
    return df

def summarize(df):
    print("\nDescriptive statistics (numeric):\n", df.describe(include=[np.number]))
    print("\nDescriptive statistics (categorical):\n", df.describe(include=[object]))

def plot_examples(df, col_hint="transaction_amount"):
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if not numeric_cols:
        print("No numeric columns available for plotting.")
        return
    col = col_hint if col_hint in df.columns else numeric_cols[0]
    print(f"Plotting using column: {col}")

    plt.figure(figsize=(8, 6))
    sns.histplot(df[col].dropna(), kde=True)
    plt.title(f"Distribution of {col}")
    plt.xlabel(col)
    plt.ylabel("Frequency")
    plt.tight_layout()
    plt.show()

    plt.figure(figsize=(8, 4))
    sns.boxplot(x=df[col].dropna())
    plt.title(f"Boxplot of {col}")
    plt.tight_layout()
    plt.show()

    if len(numeric_cols) > 1:
        plt.figure(figsize=(10, 8))
        corr = df[numeric_cols].corr()
        sns.heatmap(corr, annot=True, cmap="coolwarm", fmt=".2f")
        plt.title("Correlation Heatmap")
        plt.tight_layout()
        plt.show()
    else:
        print("Not enough numeric columns for correlation heatmap.")

def main(input_path=INPUT_CSV, output_path=OUTPUT_CSV, missing_strategy="impute"):
    df = load_data(input_path)
    show_overview(df)
    df_clean = handle_missing(df, strategy=missing_strategy)
    df_clean = remove_duplicates(df_clean)
    summarize(df_clean)
    df_clean.to_csv(output_path, index=False)
    print(f"\nCleaned file written to: {output_path}")
    plot_examples(df_clean, col_hint="transaction_amount")

if __name__ == "__main__":
    # Optionally pass: python eda_customer_transactions.py
    try:
        main()
    except Exception as e:
        print("Error:", e)
        sys.exit(1)
