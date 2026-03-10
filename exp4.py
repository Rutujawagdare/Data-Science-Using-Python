import csv
import os


filename = "students.csv"

if not os.path.exists(filename):
    print(f"️ File '{filename}' not found. Creating a sample file...\n")

    sample_data = [
        ["name", "age", "grade"],
        ["Ravi", "18", "A"],
        ["Sneha", "17", "B"],
        ["Amit", "18", "A"],
        ["Priya", "17", "C"],
        ["Karan", "19", "A"],
    ]

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(sample_data)

    print(f" '{filename}' created successfully!\n")


students = []

with open(filename, "r") as f:
    csv_reader = csv.DictReader(f)
    for row in csv_reader:
        students.append(row)

print(" Student Data:")
for s in students:
    print(s)


total_age = 0
count = 0

for s in students:
    total_age += int(s["age"])
    count += 1

average_age = total_age / count
print("\n Average Age of Students:", round(average_age, 2))


grade_count = {}

for s in students:
    grade = s["grade"]
    if grade in grade_count:
        grade_count[grade] += 1
    else:
        grade_count[grade] = 1

print("\n Number of Students by Grade:")
for grade, num in grade_count.items():
    print(f"  Grade {grade}: {num}")


sorted_students = sorted(students, key=lambda x: x["name"])

print("\n Students Sorted by Name:")
for s in sorted_students:
    print(s)


output_file = "sorted_students.csv"
with open(output_file, "w", newline="") as f:
    fieldnames = ["name", "age", "grade"]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for s in sorted_students:
        writer.writerow(s)

print(f"\n Sorted student data written to '{output_file}'.")
