def camel_case_to_snake_case(str_in: str) -> str:
#     """
#     UserTable -> user_tables
#     TaskCategories -> task_categories
#     Worspace_Members -> worspace_members
#     """
    res = []
    for idx, char in enumerate(str_in):
        if char.isupper():
            if idx != 0:
                res.append('_')
        res.append(char.lower())
    if res[-1] == 's':
        return ''.join(res)
    if res[-1] == 'y':
        res.pop()
        return f"{''.join(res)}ies"
    return f"{''.join(res)}s"

if __name__ == '__main__':
    print(camel_case_to_snake_case("UserTable"))
    print(camel_case_to_snake_case("TaskCategory"))
    print(camel_case_to_snake_case("WorspaceMembers"))