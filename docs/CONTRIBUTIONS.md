# Внески команди


## Учасник 1: Уманець Вікторія

- TODO

## Учасник 2: Романов Єгор

- TODO

## Учасник 2: Прокопцов Кірілл
<<<<<<< HEAD

- TODO
=======
Реалізовано та протестовано функціональність workspace і workspace_members (моделі, DTO, CRUD у api/crud/workspaces.py з лімітом 5 активних просторів, передачею володіння, захистом OWNER 409, каскадним soft delete і зняттям assignee_id, а також роути /api/workspaces/{workspace_id}/members...), додано OLAP-звіти workspaceTaskStatusDistribution і overdueTasksByAssignee, оформлено Gherkin-сценарії в docs/scenarios/ і покрито зміни 26 тестами.

### Коміти
| Коміт | Гілка | Що змінено |
| --- | --- | --- |
| 7429af2 | dev_kp | Додано workspace DTO |
| ee44fe9 | dev_kp | Додано workspace ORM-модель |
| b3e73e7 | dev_kp | Додано workspace members DTO |
| 59deed1 | dev_kp | Додано workspace members ORM-модель |
| 8fb6024, 7b4d90f | dev та інші | Додано моделі й DTO Workspace і WorkspaceMembers |
| 33052c4 | 9-implement-workspace-workspace-members-crud-and-api-routes | Додано CRUD workspace |
| be8a284 | 9-implement-workspace-workspace-members-crud-and-api-routes | Додано роути workspace і workspace members |
| 56f45ff | 9-implement-workspace-workspace-members-crud-and-api-routes | Виправлено назву CRUD-модуля та роути workspace |
| ea1c130 | dev | Реалізовано CRUD-сервіс і API-роути workspace та workspace members |
| 68995a4 | docs, olap, adapt_project_for_gherkin | Додано документацію та Gherkin-сценарії |
| 8b9cc45 | dev | Додано Gherkin-сценарії для документації |
| 7e6a5a0 | olap, adapt_project_for_gherkin | Реалізовано OLAP-звіти workspace |
| 6858111 | adapt_project_for_gherkin | Доповнено CRUD/роути workspace і members та DTO відповідно до сценаріїв |
| 7b8ba38 | test_cases | Додано тести workspace і workspace members  |
>>>>>>> 669639f (Update CONTRIBUTIONS.md for Kirill)
