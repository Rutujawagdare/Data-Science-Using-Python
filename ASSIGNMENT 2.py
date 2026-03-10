students=["Alice","Bob","charlie","David","Eva"]
scores=[88,42,79,95,33]
sorted_students_scores=sorted(zip(students,scores),key=lambda x:x[1],reverse=False)
sorted_students=[student for student,score in sorted_students_scores]
print("Sorted list of students by score:")
for student ,score in sorted_students_scores:
    print(f'{student}:{score}')
highest_score=max(scores)
lowest_score=min(scores)
highest_scores=[students[i] for i in range(len(scores)) if scores[i]== highest_score]
lowest_scores=[students[i] for i in range(len(scores)) if scores[i] ==lowest_score]
print(f'The Highest score is:{highest_score}({','.join(highest_scores)})')
print(f'The lowest score is:{lowest_score}({','.join(lowest_scores)})')
average_score=sum(scores)/len(scores)
print(f'The average score is:{average_score:2f}')
passing_threshold=50
passed_students=[students[i] for i in range(len(scores))if scores[i]>passing_threshold]
number_of_passed_students=len(passed_students)
print(f'the number of Passed student:{number_of_passed_students}')
print(f'student who passed:{','.join(passed_students)}')
