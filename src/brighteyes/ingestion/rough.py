from collections import Counter

list_dup = [1, 2, 2, 3, 4, 4, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 77]

items = Counter(list_dup)
duplicates = [item for item, count in items if count > 1]
print(duplicates)
