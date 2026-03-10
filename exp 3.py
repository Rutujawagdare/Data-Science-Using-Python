import os

# Step 1: Read data from the file (creates file if not found)
def read_data(filename):
    student_scores = {}

    # ✅ Check if file exists, if not create it
    if not os.path.exists(filename):
        print(f"File '{filename}' not found. Creating a sample file...")
        with open(filename, "w") as f:
            f.write("Alice,85\nBob,90\nCharlie,78\nDiana,92\n")

    # ✅ Now read the file
    with open(filename, 'r') as file:
        for line in file:
            if ',' in line:  # avoid blank or invalid lines
                name, score = line.strip().split(',')
                student_scores[name] = float(score)
    return student_scores

# Step 2: Calculate the average exam score
def calculate_average(scores):
    total_score = sum(scores.values())
    num_students = len(scores)
    return total_score / num_students if num_students > 0 else 0

# Step 3: Write student names and scores to a new text file
def write_data(filename, student_scores, average_score):
    with open(filename, 'w') as file:
        file.write("Student Name,Score\n")
        for name, score in student_scores.items():
            file.write(f"{name},{score}\n")
        file.write(f"\nAverage Score: {average_score:.2f}")

# Step 4: Main function to execute all steps
def main():
    input_filename = 'students_scores.txt'
    output_filename = 'students_scores_output.txt'

    print("Current working directory:", os.getcwd())

    # Read data (and create input file if not present)
    student_scores = read_data(input_filename)

    # Calculate average score
    average_score = calculate_average(student_scores)

    # Write results to output file
    write_data(output_filename, student_scores, average_score)

    print(f"✅ Data has been processed and saved to '{output_filename}'")

# Entry point of program
if __name__ == "__main__":
    main()
