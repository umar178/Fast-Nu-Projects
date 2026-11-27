import matplotlib.pyplot as plt

# Data from the table
placement_test = [50, 35, 35, 40, 55, 65, 35, 60, 90, 35,
                  90, 80, 60, 60, 60, 40, 55, 50, 65, 50]

course_grade = [53, 41, 61, 56, 68, 36, 11, 70, 79, 59,
                54, 91, 48, 71, 71, 47, 53, 68, 57, 79]

# Create scatter plot
plt.figure(figsize=(8, 6))
plt.scatter(placement_test, course_grade)

# Labels and title
plt.title("Placement Test vs Course Grade")
plt.xlabel("Placement Test Score")
plt.ylabel("Course Grade")

# Grid for readability
plt.grid(True)

# Show the plot
plt.show()