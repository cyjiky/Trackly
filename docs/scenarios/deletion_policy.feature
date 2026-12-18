Feature: Правила м'якого та жорсткого видалення
  Як команда Trackly
  Я хочу єдину зрозумілу поведінку видалення для всіх сутностей
  Щоб клієнти API, тести й аналітика працювали передбачувано

  Background:
    Given базовий URL API — "/api"
    And чиста база даних
    And діючий користувач — {user_id}

  @soft-delete
  Scenario Outline: Повторне видалення м'яко видаленої сутності повертає 404
    Given м'яко видалена сутність <сутність> з id <entity_id>
    When діючий користувач надсилає DELETE-запит на "<endpoint>"
    Then статус відповіді дорівнює 404
    And сутність усе ще має непорожній "deleted_at"
    And збережене значення "deleted_at" не змінилося

    Examples:
      | сутність          | entity_id | endpoint                    | delete_event          | not_found_event          |
      | звичка            | 101       | /api/habits/101             | habit.delete          | habit.not_found          |
      | категорія звичок  | 102       | /api/habits/category/102    | habit_category.delete | habit_category.not_found |
      | завдання          | 103       | /api/tasks/103/             | task.delete           | task.not_found           |
      | категорія завдань | 104       | /api/tasks/category/104/    | task_category.delete  | task_category.not_found  |
      | workspace         | 105       | /api/workspaces/105         | workspace.delete      | workspace.not_found      |

  @hard-delete
  Scenario Outline: Повторне видалення жорстко видаленої сутності повертає 404
    Given жорстко видалена сутність <сутність> з id <entity_id>
    When діючий користувач надсилає DELETE-запит на "<endpoint>"
    Then статус відповіді дорівнює 404
    And база даних не містить сутність <сутність> з id <entity_id>

    Examples:
      | сутність          | entity_id | endpoint                                   | delete_event            | not_found_event            |
      | виконання звички  | 202       | /api/habits/completion/202                 | habit_completion.delete | habit_completion.not_found |
      | учасник workspace | 203       | /api/workspaces/{workspace_id}/members/203 | workspace_member.remove | workspace_member.not_found |

  @soft-delete
  Scenario: М'яке видалення звички зберігає виконання та ховає її
    Given активна звичка {habit_id} з виконаннями {first_completion_id} та {second_completion_id} належить {user_id}
    When діючий користувач надсилає DELETE-запит на "/api/habits/{habit_id}"
    Then статус відповіді дорівнює 204
    And звичка має непорожній "deleted_at"
    And обидва виконання все ще існують
    And GET-запит на "/api/habits/{habit_id}" повертає 404
    And звички немає в списку з "/api/habits/"

  @soft-delete @wip
  Scenario Outline: М'яке видалення категорії каскадно ховає вміст
    Given категорія <тип> {category_id} належить {user_id}
    And <вміст> належать категорії {category_id}
    When діючий користувач надсилає DELETE-запит на "<endpoint>"
    Then статус відповіді дорівнює 204
    And категорія та <вміст> мають непорожній "deleted_at"
    And GET-запит на "<get_endpoint>" повертає 404

    Examples:
      | тип     | вміст                                        | endpoint                           | event                 | cascade | get_endpoint                 |
      | звичок  | звички {first_habit_id} та {second_habit_id} | /api/habits/category/{category_id} | habit_category.deleted | habits  | /api/habits/{first_habit_id} |
      | завдань | завдання {first_task_id} та {second_task_id} | /api/tasks/category/{category_id}/ | task_category.deleted  | tasks   | /api/tasks/{first_task_id}/  |

  @soft-delete @wip
  Scenario: М'яке видалення workspace каскадно ховає завдання та категорії
    Given workspace {workspace_id} належить {user_id} і має учасника {member_id}
    And workspace {workspace_id} має завдання {task_id} та категорію завдань {category_id}
    When діючий користувач надсилає DELETE-запит на "/api/workspaces/{workspace_id}"
    Then статус відповіді дорівнює 204
    And workspace, завдання {task_id} та категорія {category_id} мають непорожній "deleted_at"
    And GET-запит на "/api/workspaces/{workspace_id}" повертає 404 для {user_id} і для {member_id}
    And GET-запит на "/api/tasks/{task_id}/" повертає 404

  @hard-delete
  Scenario: Жорстке видалення користувача прибирає дані та знімає призначення
    Given користувач {user_id} володіє звичкою, завданням і категорією
    And інший користувач має завдання {other_task_id}, призначене на {user_id}
    When діючий користувач надсилає DELETE-запит на "/api/users/"
    Then статус відповіді дорівнює 204
    And дані користувача видалені
    And завдання {other_task_id} існує без виконавця

  @hard-delete @wip
  Scenario: Жорстке видалення учасника workspace знімає призначення завдань
    Given workspace {workspace_id} належить {owner_id}
    And користувач {member_id} має "ACTIVE" членство в workspace {workspace_id}
    And завдання {task_id} у workspace {workspace_id} призначене на {member_id}
    When діючий користувач надсилає DELETE-запит на "/api/workspaces/{workspace_id}/members/{member_id}"
    Then статус відповіді дорівнює 204
    And користувач {member_id} більше не є учасником
    And завдання {task_id} існує без виконавця

  Scenario Outline: Видалення без прав відхиляється
    Given <умова>
    When <актор> надсилає DELETE-запит на "<endpoint>"
    Then статус відповіді дорівнює <status>
    And <ресурс> не видалений

    Examples:
      | умова                                                              | актор             | endpoint                       | status | event                     | ресурс                    |
      | завдання {task_id} створив {owner_id}, діючий — {user_id}          | діючий користувач | /api/tasks/{task_id}/          | 403    | task.delete_forbidden     | завдання {task_id}        |
      | workspace {workspace_id} належить {owner_id}, діючий — ADMIN {user_id} | діючий користувач | /api/workspaces/{workspace_id} | 403    | workspace.delete_forbidden | workspace {workspace_id}  |
      | workspace {workspace_id} належить {owner_id}, {user_id} не учасник  | діючий користувач | /api/workspaces/{workspace_id} | 404    | workspace.not_found        | workspace {workspace_id}  |

  @soft-delete @wip
  Scenario: М'яке видалення звички та завдання зникає з OLAP
    Given користувач {user_id} має активну звичку {kept_habit_id} з 1 виконанням "COMPLETED"
    And користувач {user_id} має активну звичку {deleted_habit_id} з 2 виконаннями "COMPLETED"
    And workspace {workspace_id} має активного учасника {user_id}
    And завдання {kept_task_id} у workspace {workspace_id} призначене на {user_id}
    And завдання {deleted_task_id} у workspace {workspace_id} призначене на {user_id}
    When діючий користувач надсилає DELETE-запит на "/api/habits/{deleted_habit_id}"
    And діючий користувач надсилає DELETE-запит на "/api/tasks/{deleted_task_id}/"
    Then статус відповіді дорівнює 204
    When користувач {user_id} надсилає GET-запит на "/api/olap/habitCompletionsStatusDistribution"
    Then статус відповіді дорівнює 200
    And відповідь містить лише рядок "COMPLETED" з 1 виконанням
    When користувач {user_id} надсилає GET-запит на "/api/olap/userTaskLoadOverWorkspace?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_id} має assigned_tasks 1

  @hard-delete
  Scenario: Жорстке видалення виконання та завдання зникає з OLAP
    Given активна звичка {habit_id} належить {user_id}
    And звичка {habit_id} має виконання {completion_id} та {other_completion_id} зі статусом "COMPLETED"
    And workspace {workspace_id} має активного учасника {user_id}
    And завдання {kept_task_id} та {deleted_task_id} у workspace {workspace_id} призначені на {user_id}
    When діючий користувач надсилає DELETE-запит на "/api/habits/completion/{completion_id}"
    And діючий користувач надсилає DELETE-запит на "/api/tasks/{deleted_task_id}/?hard=true"
    Then статус відповіді дорівнює 204
    When користувач {user_id} надсилає GET-запит на "/api/olap/habitCompletionsStatusDistribution"
    Then статус відповіді дорівнює 200
    And відповідь містить лише рядок "COMPLETED" з 1 виконанням
    When користувач {user_id} надсилає GET-запит на "/api/olap/userTaskLoadOverWorkspace?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_id} має assigned_tasks 1
