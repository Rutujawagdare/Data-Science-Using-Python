print("Rutuja Wagdare\n")
print("RBTL25CS224\n")

# String declaration
text = "Hello, Python"

# Accessing characters
print(text[0])    # H
print(text[-1])   # n

# Slicing / Substring
print(text[0:5])  # Hello
print(text[7:])   # Python

# String length
print(len(text))  # 13

# Concatenation
greeting = text + " World"
print(greeting)   # Hello, Python World

# Repetition
print(text * 2)   # Hello, PythonHello, Python

# Changing case
print(text.upper())  # HELLO, PYTHON
print(text.lower())  # hello, python

# ================== LIST ==================
numbers = [1, 2, 3, 4, 5]

# Accessing elements
print(numbers[0])    # 1
print(numbers[-1])   # 5

# Slicing
print(numbers[1:4])  # [2, 3, 4]

# Adding elements
numbers.append(6)
numbers.insert(2, 10)
print(numbers)       # [1, 2, 10, 3, 4, 5, 6]

# Removing elements
numbers.remove(10)
numbers.pop()
print(numbers)       # [1, 2, 3, 4, 5]

# Updating elements
numbers[0] = 100
print(numbers)       # [100, 2, 3, 4, 5]

# Check existence
print(3 in numbers)

# ================== TUPLE ==================
numbers = (1, 2, 3, 4, 5)

# Accessing elements
print(numbers[0])    # 1
print(numbers[-1])   # 5

# Slicing
print(numbers[1:4])  # (2, 3, 4)

# Tuple packing
t = 10, 20, 30
print(t)             # (10, 20, 30)

# Tuple unpacking
a, b, c = t
print(a, b, c)       # 10 20 30

# Length of tuple
print(len(numbers))   # 5

# Check existence
print(3 in numbers)   # True

# Concatenation
t2 = numbers + (6, 7)
print(t2)             # (1, 2, 3, 4, 5, 6, 7)

# Repetition
print(t * 2)

# ================== DICTIONARY ==================
student = {"name": "Rutuja", "age": 20, "course": "Python"}

print("Dictionary:", student)
print("Name:", student["name"])

# Add new key-value
student["grade"] = "A"
print("After adding grade:", student)

# Update value
student["age"] = 21
print("After updating age:", student)

# Remove a key
del student["course"]
print("After deleting course:", student)

# keys, values, items
print("Keys:", student.keys())
print("Values:", student.values())
print("Items:", student.items())

# Loop through dictionary
for key, value in student.items():
    print(key, ":", value)

# ================== SET ==================
a = set([1, 2, 3, 4])
b = set([3, 4, 5, 6])
frozen = frozenset([1, 2, 3, 4])

print("a:", a)
print("b:", b)
print("frozen:", frozen)

# Basic membership & length
print(2 in a)    # True
print(7 in a)    # False
print(len(a))    # 4

# Set arithmetic
u = a | b                      
i = a & b                       
d = a - b                       
sd = a ^ b                    

print("union:", u)
print("intersection:", i)
print("difference a-b:", d)
print("sym diff:", sd)
