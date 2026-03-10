import sys
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# File paths
INPUT_CSV = "annual-enterprise-survey-2024-financial-year-provisional"
OUTPUT_CSV = "customer_transactions_cleaned.csv"


# ✅ Step 1: Prevent csv.py naming conflict
def check_conflicts():
    if os.path.exists("csv.py"):
        print("⚠️ WARNING: A file named 'csv.py' exists in this folder.")
        print("Rename or remove it — it conflicts with Python's built-in csv module.\n")
        sys.exit(1)


# ✅ Step 2: Load CSV file safely
def load_data(path):
    try:
        return pd.read_csv(path)
    except FileNotFoundError:
        raise FileNotFoundError(f"Input file not found: {path}")


# ✅ Step 3: Display dataset overview
def show_overview(df):
    print("\n--- DATA OVERVIEW ---")
    print("Shape:", df.shape)
    print("\nFirst 5 rows:\n", df.head())
    print("\nInfo:")
    df.info()
    print("\nMissing values per column:\n", df.isnull().sum())


# ✅ Step 4: Handle missing values
def handle_missing(df, strategy="impute"):
    df = df.copy()
    if strategy == "drop":
        return df.dropna().reset_index(drop=True)
    if strategy == "ffill":
        return df.fillna(method="ffill").fillna(method="bfill")

    # Default strategy: impute numeric with mean, categorical with mode
    num_cols = df.select_dtypes(include=[np.number]).columns
    cat_cols = df.select_dtypes(exclude=[np.number]).columns

    for c in num_cols:
        if df[c].isnull().any():
            df[c].fillna(df[c].mean(), inplace=True)
    for c in cat_cols:
        if df[c].isnull().any():
            modes = df[c].mode()
            df[c].fillna(modes.iloc[0] if not modes.empty else "", inplace=True)
    return df


# ✅ Step 5: Remove duplicates
def remove_duplicates(df):
    before = df.duplicated().sum()
    df = df.drop_duplicates().reset_index(drop=True)
    after = df.duplicated().sum()
    print(f"\nDuplicate rows before: {before}, after cleaning: {after}")
    return df


# ✅ Step 6: Summary statistics
def summarize(df):
    print("\n--- DESCRIPTIVE STATISTICS ---")
    print("\nNumeric Columns:\n", df.describe(include=[np.number]))
    print("\nCategorical Columns:\n", df.describe(include=[object]))


# ✅ Step 7: Visualization
def plot_examples(df, col_hint="transaction_amount"):
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if not numeric_cols:
        print("No numeric columns available for plotting.")
        return

    col = col_hint if col_hint in df.columns else numeric_cols[0]
    print(f"\nPlotting using column: {col}")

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


# ✅ Step 8: Main function
def main(input_path=INPUT_CSV, output_path=OUTPUT_CSV, missing_strategy="impute"):
    check_conflicts()

    # Auto-create sample dataset if missing
    if not os.path.exists(input_path):
        print(f"File '{input_path}' not found. Creating sample dataset...\n")
        sample_data = {
            "customer_id": [1, 2, 3, 4, 5],
            "transaction_amount": [250, 480, np.nan, 300, 700],
            "transaction_type": ["online", "offline", "online", np.nan, "offline"],
            "region": ["North", "East", "West", "South", "North"]
        }
        pd.DataFrame(sample_data).to_csv(input_path, index=False)
        print(f"Sample dataset '{input_path}' created successfully!\n")

    # Load and process dataset
    df = load_data(input_path)
    show_overview(df)
    df_clean = handle_missing(df, strategy=missing_strategy)
    df_clean = remove_duplicates(df_clean)
    summarize(df_clean)

    # Save cleaned dataset
    df_clean.to_csv(output_path, index=False)
    print(f"\n✅ Cleaned file written to: {output_path}")

    # Plot examples
    plot_examples(df_clean, col_hint="transaction_amount")


# ✅ Step 9: Entry point
if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("\n❌ Error:", e)
        sys.exit(1)
