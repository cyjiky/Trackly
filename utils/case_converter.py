def camel_case_to_snake_case(str_in: str) -> str:
#     """
#     UserTable -> user_table
#     TaskCategories -> task_categories
#     Worspace_Members -> worspace__members
#     """
    res = []
    for idx, char in enumerate(str_in):
        if char.isupper():
            if idx != 0:
                res.append('_')
        res.append(char.lower())
    return ''.join(res)

if __name__ == '__main__':
    print(camel_case_to_snake_case("UserTable"))
    print(camel_case_to_snake_case("TaskCategories"))
    print(camel_case_to_snake_case("Worspace_Members"))