Feature: Основні сценарії Trackly
  Як користувач Trackly
  Я хочу керувати акаунтом, звичками, завданнями та workspace
  Щоб планувати роботу й відстежувати прогрес

  Background:
    Given базовий URL API — "/api"
    And чиста база даних


  Scenario: Вхід користувача та отримання поточного профілю
    Given існує користувач {user_id} з email "ada@example.com" та паролем "secret123"
    When користувач надсилає POST-запит на "/api/auth/login" з username "ada@example.com" та паролем "secret123"
    Then статус відповіді дорівнює 200
    And відповідь містить "access_token" та "token_type" "Bearer"
    When користувач надсилає GET-запит на "/api/auth/me" з Bearer-токеном
    Then статус відповіді дорівнює 200
    And відповідь містить email "ada@example.com" та не містить пароль

  Scenario Outline: Захищений запит без дійсного токена повертає 401
    Given користувач <стан токена>
    When користувач надсилає GET-запит на "/api/users/"
    Then статус відповіді дорівнює 401
    And відповідь містить заголовок "WWW-Authenticate" зі значенням "Bearer"

    Examples:
      | стан токена            |
      | не має токена          |
      | має невалідний токен   |
      | має прострочений токен |


  Scenario: Реєстрація користувача
    When діючий користувач надсилає POST-запит на "/api/users/" з нікнеймом "ada", email "ada@example.com" та паролем "secret123"
    Then статус відповіді дорівнює 201
    And відповідь містить нікнейм "ada", email "ada@example.com" та часовий пояс "Etc/UTC"
    And відповідь не містить пароль

  Scenario Outline: Невалідна або повторна реєстрація відхиляється
    Given стан бази: <стан>
    When діючий користувач надсилає POST-запит на "/api/users/" з email "<email>"
    Then статус відповіді дорівнює <status>
    And помилка стосується "email"

    Examples:
      | стан                               | email           | status | event             |
      | порожня                            | not-an-email    | 422    | validation_failed |
      | користувач з email ada@example.com | ada@example.com | 409    | conflict          |

  Scenario: Отримання та оновлення профілю
    Given існує користувач {user_id} з нікнеймом "ada"
    When діючий користувач надсилає GET-запит на "/api/users/{user_id}/"
    Then статус відповіді дорівнює 200
    When діючий користувач надсилає PATCH-запит на "/api/users/" з ім'ям "Augusta King"
    Then статус відповіді дорівнює 200
    And відповідь містить ім'я "Augusta King"

  Scenario: Видалення акаунта з каскадом
    Given користувач {user_id} володіє звичкою, завданням і категорією
    And інший користувач має завдання, призначене на {user_id}
    When діючий користувач надсилає DELETE-запит на "/api/users/"
    Then статус відповіді дорівнює 204
    And дані користувача видалені
    And завдання іншого користувача існує без виконавця


  Scenario: Створення звички
    When діючий користувач надсилає POST-запит на "/api/habits/" з назвою "Morning run"
    Then статус відповіді дорівнює 201
    And відповідь містить назву "Morning run", статус "ACTIVE" та часовий пояс "Etc/UTC"
    And звичка має frequency_days [1, 2, 3, 4, 5, 6, 7] і category_id null

  Scenario Outline: Невалідний розклад звички відхиляється
    When діючий користувач надсилає POST-запит на "/api/habits/" з назвою "Invalid habit" та frequency_days <frequency_days>
    Then статус відповіді дорівнює 422
    And звичка не створена

    Examples:
      | frequency_days |
      | [1, 1, 2]      |
      | [0, 1, 2]      |
      | []             |

  Scenario: Список звичок фільтрує за статусом і приховує видалені
    Given у користувача {user_id} є активна, призупинена та м'яко видалена звичка
    When діючий користувач надсилає GET-запит на "/api/habits/?status=ACTIVE"
    Then статус відповіді дорівнює 200
    And список містить лише активну звичку

  Scenario: Виконання звички та конфлікт одного статусу на день
    Given активна звичка {habit_id} належить користувачу {user_id}
    When діючий користувач надсилає POST-запит на "/api/habits/completion" для звички {habit_id} на "2026-12-18" зі статусом "COMPLETED"
    Then статус відповіді дорівнює 201
    When діючий користувач надсилає POST-запит на "/api/habits/completion" для звички {habit_id} на "2026-12-18" зі статусом "SKIPPED"
    Then статус відповіді дорівнює 409
    And наявне виконання зберігає статус "COMPLETED"

  Scenario: Список виконань фільтрується за датою та статусом
    Given звичка {habit_id} має виконання "COMPLETED" на "2026-12-16", "SKIPPED" на "2026-12-17" та "COMPLETED" на "2026-12-18"
    When діючий користувач надсилає GET-запит на "/api/habits/{habit_id}/completion?date_from=2026-12-17&date_to=2026-12-18&status=COMPLETED"
    Then статус відповіді дорівнює 200
    And список містить лише виконання на "2026-12-18" зі статусом "COMPLETED"

  Scenario Outline: Серія враховує розклад
    Given активна звичка {habit_id} має розклад <розклад> і виконання <виконання>
    When діючий користувач запитує серію на "<дата>"
    Then статус відповіді дорівнює 200
    And поточна серія дорівнює <серія>

    Examples:
      | розклад               | виконання                                       | дата       | серія |
      | [1, 2, 3, 4, 5, 6, 7] | 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17 | 2026-12-17 | 4     |
      | [1, 2, 4, 5, 6, 7]    | 2026-12-14, 2026-12-15, 2026-12-17             | 2026-12-17 | 3     |
      | [1, 2, 3, 4, 5, 6, 7] | 2026-12-14, 2026-12-15                         | 2026-12-16 | 0     |

  Scenario: Категорія звичок: створення та унікальність
    When діючий користувач надсилає POST-запит на "/api/habits/category" з назвою "Health"
    Then статус відповіді дорівнює 201
    When діючий користувач повторно надсилає POST-запит на "/api/habits/category" з назвою "Health"
    Then статус відповіді дорівнює 409
    And помилка повідомляє, що "name" уже використовується


  Scenario: Створення особистого завдання
    When діючий користувач надсилає POST-запит на "/api/tasks/" з назвою "Write report"
    Then статус відповіді дорівнює 201
    And відповідь містить назву "Write report" та статус "OPEN"
    And workspace_id, assignee_id та deadline дорівнюють null

  Scenario: Створення завдання workspace з призначенням
    Given workspace {workspace_id} має учасників {user_id} та {assignee_id}
    When діючий користувач надсилає POST-запит на "/api/tasks/" з назвою "Prepare release notes", workspace {workspace_id}, виконавцем {assignee_id} та пріоритетом 2
    Then статус відповіді дорівнює 201
    And відповідь містить workspace_id {workspace_id}, assignee_id {assignee_id} та пріоритет 2

  Scenario Outline: Некоректне завдання відхиляється
    Given <умова>
    When діючий користувач надсилає POST-запит на "/api/tasks/" з назвою "Task" та <параметри>
    Then статус відповіді дорівнює <status>
    And завдання не створене

    Examples:
      | умова                                                             | параметри                                            | status | event                    |
      | користувач {outsider_id} не є учасником workspace {workspace_id}  | workspace {workspace_id} та виконавцем {outsider_id} | 409    | task.assignee_not_member |
      | база порожня                                                      | дедлайном "2020-01-01T00:00:00"                      | 400    | task.bad_request         |

  Scenario: Учасник без прав не редагує завдання
    Given workspace {workspace_id} має учасника {member_id} з роллю "MEMBER"
    And завдання {task_id} створив {owner_id}
    When діючий користувач надсилає PATCH-запит на "/api/tasks/{task_id}/" зі статусом "DONE"
    Then статус відповіді дорівнює 403
    And завдання зберігає статус "OPEN"

  Scenario: Категорія завдань: створення та унікальність
    When діючий користувач надсилає POST-запит на "/api/tasks/category/" з назвою "Work"
    Then статус відповіді дорівнює 201
    When діючий користувач повторно надсилає POST-запит на "/api/tasks/category/" з назвою "Work"
    Then статус відповіді дорівнює 409
    And помилка повідомляє, що "name" уже використовується


  @wip
  Scenario: Workspace: створення, ліміт і список
    When діючий користувач надсилає POST-запит на "/api/workspaces/" з назвою "Product team"
    Then статус відповіді дорівнює 201
    And користувач {user_id} є "OWNER" у workspace {workspace_id}
    Given користувач {user_id} уже володіє 5 активними workspace
    When діючий користувач надсилає POST-запит на "/api/workspaces/" з назвою "Sixth workspace"
    Then статус відповіді дорівнює 409
    When діючий користувач надсилає GET-запит на "/api/workspaces/"
    Then статус відповіді дорівнює 200
    And список не містить м'яко видалений workspace

  @wip
  Scenario: Workspace: передача володіння
    Given workspace {workspace_id} належить {user_id} і має учасника {member_id} з роллю "ADMIN"
    When діючий користувач надсилає PATCH-запит на "/api/workspaces/{workspace_id}/members/{member_id}" з роллю "OWNER"
    Then статус відповіді дорівнює 200
    And workspace {workspace_id} має owner_id {member_id}
    And {member_id} має роль "OWNER", а {user_id} має роль "ADMIN"

  @wip
  Scenario: Учасники: запрошення, прийняття та права
    Given workspace {workspace_id} належить {owner_id}
    And користувач {invitee_id} існує
    And користувач {member_id} має роль "MEMBER" у workspace {workspace_id}
    When діючий користувач надсилає POST-запит на "/api/workspaces/{workspace_id}/members" для {invitee_id} з роллю "MEMBER"
    Then статус відповіді дорівнює 201
    When користувач {invitee_id} надсилає PATCH-запит на "/api/workspaces/{workspace_id}/members/{invitee_id}" зі статусом "ACTIVE"
    Then статус відповіді дорівнює 200
    When користувач {member_id} надсилає POST-запит на "/api/workspaces/{workspace_id}/members" для {invitee_id}
    Then статус відповіді дорівнює 403

  @wip
  Scenario: Учасники: захист власника та видалення
    Given workspace {workspace_id} належить {owner_id} і має учасника {member_id}
    And завдання {task_id} у workspace {workspace_id} призначене на {member_id}
    When діючий користувач надсилає DELETE-запит на "/api/workspaces/{workspace_id}/members/{member_id}"
    Then статус відповіді дорівнює 204
    And завдання {task_id} існує без виконавця
    And користувач {member_id} більше не має доступу до workspace {workspace_id}
    When діючий користувач надсилає DELETE-запит на "/api/workspaces/{workspace_id}/members/{owner_id}"
    Then статус відповіді дорівнює 409
    And власник {owner_id} досі є учасником workspace {workspace_id}
