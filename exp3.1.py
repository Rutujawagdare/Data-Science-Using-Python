import os

# Function to manipulate string: convert to uppercase & reverse each word
def manipulate_string(text):
    # Convert to uppercase
    text_upper = text.upper()
    # Reverse each word
    words = text_upper.split()
    reversed_words = [word[::-1] for word in words]
    return " ".join(reversed_words)

# Function to read input, process text, and write to output file
def process_file(input_file, output_file):
    try:
        # ✅ Create file automatically if it doesn't exist
        if not os.path.exists(input_file):
            print(f"File '{input_file}' not found. Creating a sample file...")
            with open(input_file, "w") as f:
                f.write("Hello world from Python\nThis is a test line")

        # ✅ Read content from file
        with open(input_file, "r") as file:
            content = file.read()

        # Process the content
        modified_content = manipulate_string(content)

        # ✅ Write modified content to output file
        with open(output_file, "w") as file:
            file.write(modified_content)

        print(f"✅ Content has been processed and written to '{output_file}'.")

    except Exception as e:
        print(f"⚠️ An error occurred: {e}")

# Main execution block
if __name__ == "__main__":
    input_file = "input3_3.txt"
    output_file = "output3_3.txt"

    print("📂 Current working directory:", os.getcwd())
    process_file(input_file, output_file)
