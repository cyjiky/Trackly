Feature: OLAP-аналітика
  Як користувач Trackly або учасник workspace
  Я хочу отримувати статистику щодо звичок і завдань
  Щоб розуміти свою продуктивність і балансувати навантаження команди

  Background:
    Given базовий URL API — "/api"
    And чиста база даних


  @olap
  Scenario: Розподіл статусів виконання звичок
    Бізнес-питання: як розподілені мої відмітки виконання звичок за статусами?
    Метрики: completions = COUNT(*) у розрізі статусу виконання.
    Фільтри: лише звички діючого користувача; без фільтра за датами.
    Очікуваний результат: один рядок на кожен статус, який має виконання.

    Given користувач {user_id} має звички з виконаннями "COMPLETED", "SKIPPED", "MISSED" та "PARTIALLY_COMPLETED"
    When користувач {user_id} надсилає GET-запит на "/api/olap/habitCompletionsStatusDistribution"
    Then статус відповіді дорівнює 200
    And відповідь містить рівно такі рядки:
      | completion_status   | completions |
      | COMPLETED           | 3           |
      | SKIPPED             | 1           |
      | MISSED              | 2           |
      | PARTIALLY_COMPLETED | 1           |

  @olap @wip
  Scenario: М'яко видалені звички не враховуються в розподілі виконань
    Бізнес-питання: чи потрапляють виконання м'яко видалених звичок у звіт?
    Метрики: completions = COUNT(*) лише для активних звичок.
    Фільтри: діючий користувач; звички з "deleted_at" = null.
    Очікуваний результат: лише статуси активних звичок.

    Given користувач {user_id} має активну звичку з 2 виконаннями "COMPLETED" та 1 "SKIPPED"
    And користувач {user_id} має м'яко видалену звичку з 5 виконаннями "COMPLETED" та 2 "MISSED"
    When користувач {user_id} надсилає GET-запит на "/api/olap/habitCompletionsStatusDistribution"
    Then статус відповіді дорівнює 200
    And відповідь містить лише рядки "COMPLETED" з 2 та "SKIPPED" з 1

  @olap
  Scenario: Розподіл виконань звичок при відсутності історії
    Бізнес-питання: що показує звіт, якщо в користувача ще немає жодного виконання?
    Метрики: кількість виконань за статусами.
    Фільтри: лише звички діючого користувача.
    Очікуваний результат: порожній список.

    Given користувач {user_id} має активну звичку без виконань
    When користувач {user_id} надсилає GET-запит на "/api/olap/habitCompletionsStatusDistribution"
    Then статус відповіді дорівнює 200
    And відповідь є порожнім списком

  @olap
  Scenario: Розподіл виконань не враховує інших користувачів
    Бізнес-питання: чи впливають виконання інших користувачів на мій звіт?
    Метрики: completions = COUNT(*) лише для звичок діючого користувача.
    Фільтри: creator_id діючого користувача.
    Очікуваний результат: лише статуси й кількості діючого користувача.

    Given користувач {user_id} має активну звичку з 2 виконаннями "COMPLETED" та 1 "SKIPPED"
    And інший користувач має активну звичку з 4 виконаннями "COMPLETED" та 3 "MISSED"
    When користувач {user_id} надсилає GET-запит на "/api/olap/habitCompletionsStatusDistribution"
    Then статус відповіді дорівнює 200
    And відповідь містить лише рядки "COMPLETED" з 2 та "SKIPPED" з 1


  @olap
  Scenario: Навантаження завдань на активних учасників workspace
    Бізнес-питання: наскільки рівномірно розподілені завдання між учасниками workspace?
    Метрики: assigned_tasks, created_tasks, average_assigned_tasks та deviation_from_avg_tasks_assigned.
    Фільтри: workspace_id; лише учасники без статусу DEACTIVATED.
    Очікуваний результат: один рядок на кожного активного учасника.

    Given workspace {workspace_id} має активних учасників {user_a}, {user_b} та {user_c}
    And на {user_a} призначено 4 завдання, а створив він 1
    And на {user_b} призначено 2 завдання, а створив він 3
    And на {user_c} призначено 0 завдань, а створив він 0
    When користувач {user_a} надсилає GET-запит на "/api/olap/userTaskLoadOverWorkspace?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_a} має assigned_tasks 4 та created_tasks 1
    And рядок для {user_b} має assigned_tasks 2 та created_tasks 3
    And рядок для {user_c} має assigned_tasks 0 та created_tasks 0

  @olap
  Scenario: М'яко видалені завдання не впливають на навантаження учасників
    Бізнес-питання: як м'яко видалені завдання впливають на assigned_tasks і created_tasks?
    Метрики: assigned_tasks та created_tasks без видалених завдань.
    Фільтри: workspace_id; м'яко видалені завдання не враховуються.
    Очікуваний результат: рядки лише з активними завданнями.

    Given workspace {workspace_id} має активних учасників {user_a} та {user_b}
    And на {user_a} призначено 2 активні завдання, а створив він 1
    And на {user_b} призначено 0 активних завдань, а створив він 1
    And м'яко видалені завдання призначені на {user_a} та {user_b}
    When користувач {user_a} надсилає GET-запит на "/api/olap/userTaskLoadOverWorkspace?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_a} має assigned_tasks 2 та created_tasks 1
    And рядок для {user_b} має assigned_tasks 0 та created_tasks 1

  @olap
  Scenario: Навантаження на новий workspace без завдань
    Бізнес-питання: які метрики показує workspace, у якому ще немає завдань?
    Метрики: assigned_tasks та created_tasks.
    Фільтри: workspace_id; активні учасники.
    Очікуваний результат: рядки для всіх активних учасників із нульовими метриками.

    Given workspace {workspace_id} має активних учасників {user_a} та {user_b}
    And у workspace {workspace_id} немає завдань
    When користувач {user_a} надсилає GET-запит на "/api/olap/userTaskLoadOverWorkspace?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_a} має assigned_tasks 0 та created_tasks 0
    And рядок для {user_b} має assigned_tasks 0 та created_tasks 0

  @olap
  Scenario: Деактивовані учасники не враховуються в навантаженні workspace
    Бізнес-питання: чи впливають деактивовані учасники на середнє навантаження?
    Метрики: assigned_tasks та created_tasks лише для активних учасників.
    Фільтри: workspace_id; учасники зі статусом DEACTIVATED не враховуються.
    Очікуваний результат: рядок лише для активного учасника.

    Given workspace {workspace_id} має активного учасника {user_a} та деактивованого {user_d}
    And на {user_a} призначено 1 завдання, а створив він 1
    And на {user_d} призначено 5 завдань
    When користувач {user_a} надсилає GET-запит на "/api/olap/userTaskLoadOverWorkspace?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And відповідь має 1 рядок для {user_a}
    And у відповіді немає рядка для {user_d}


  @olap @wip
  Scenario: Розподіл завдань workspace за статусами
    Бізнес-питання: як розподілені завдання workspace між статусами?
    Метрики: tasks = COUNT(*) завдань у розрізі статусу.
    Фільтри: workspace_id; м'яко видалені завдання не враховуються.
    Очікуваний результат: один рядок на кожен статус завдань.

    Given workspace {workspace_id} має 2 завдання "OPEN", 1 "IN_PROGRESS" та 3 "DONE"
    When користувач {user_id} надсилає GET-запит на "/api/olap/workspaceTaskStatusDistribution?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And відповідь містить рівно такі рядки:
      | status      | tasks |
      | OPEN        | 2     |
      | IN_PROGRESS | 1     |
      | DONE        | 3     |

  @olap @wip
  Scenario: М'яко видалені завдання не враховуються в розподілі статусів
    Бізнес-питання: чи потрапляють м'яко видалені завдання в розподіл статусів?
    Метрики: tasks = COUNT(*) лише для активних завдань.
    Фільтри: workspace_id; завдання з "deleted_at" = null.
    Очікуваний результат: лічильники лише активних завдань.

    Given workspace {workspace_id} має 1 активне завдання "OPEN" та 2 активні "DONE"
    And workspace {workspace_id} має м'яко видалене завдання "OPEN"
    When користувач {user_id} надсилає GET-запит на "/api/olap/workspaceTaskStatusDistribution?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And відповідь містить лише рядки "OPEN" з 1 та "DONE" з 2


  @olap @wip
  Scenario: Прострочені завдання workspace у розрізі виконавців
    Бізнес-питання: у кого в workspace є прострочені завдання?
    Метрики: overdue_tasks = COUNT(*) прострочених завдань на виконавця.
    Фільтри: workspace_id; deadline раніше поточного часу; статус не "DONE".
    Очікуваний результат: один рядок на виконавця.

    Given workspace {workspace_id} має активних учасників {user_a} та {user_b}
    And на {user_a} призначено 2 прострочені завдання "OPEN"
    And на {user_b} призначено 1 прострочене завдання "IN_PROGRESS"
    And на {user_a} призначено виконане завдання з дедлайном у минулому
    When користувач {user_a} надсилає GET-запит на "/api/olap/overdueTasksByAssignee?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_a} має overdue_tasks 2
    And рядок для {user_b} має overdue_tasks 1

  @olap @wip
  Scenario: М'яко видалені прострочені завдання не враховуються
    Бізнес-питання: чи впливають м'яко видалені прострочені завдання на overdue_tasks?
    Метрики: overdue_tasks = COUNT(*) лише активних прострочених завдань.
    Фільтри: workspace_id; deadline раніше поточного часу; завдання з "deleted_at" = null.
    Очікуваний результат: рядок виконавця містить лише активні прострочені завдання.

    Given workspace {workspace_id} має активного учасника {user_a}
    And на {user_a} призначено 1 активне прострочене завдання "OPEN"
    And на {user_a} призначено м'яко видалене прострочене завдання "OPEN"
    When користувач {user_a} надсилає GET-запит на "/api/olap/overdueTasksByAssignee?workspace_id={workspace_id}"
    Then статус відповіді дорівнює 200
    And рядок для {user_a} має overdue_tasks 1
