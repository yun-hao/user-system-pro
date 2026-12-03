def _create_user(client, name: str = "张三", age: int = 20) -> int:
    resp = client.post("/users", json={"name": name, "age": age})
    assert resp.status_code == 201
    return resp.json()["id"]


def test_task_crud(client):
    user_id = _create_user(client)

    # Create
    resp = client.post(
        f"/users/{user_id}/tasks",
        json={"title": "学习 FastAPI", "priority": "high"},
    )
    assert resp.status_code == 201
    created = resp.json()
    task_id = created["id"]
    assert isinstance(task_id, int)
    assert created["title"] == "学习 FastAPI"
    assert created["status"] == "todo"
    assert created["priority"] == "high"
    assert created["user_id"] == user_id
    assert "created_at" in created

    # Read
    resp = client.get(f"/tasks/{task_id}")
    assert resp.status_code == 200
    fetched = resp.json()
    assert fetched["id"] == task_id
    assert fetched["title"] == "学习 FastAPI"
    assert fetched["status"] == "todo"
    assert fetched["priority"] == "high"

    # Update (title / status / priority)
    resp = client.patch(
        f"/tasks/{task_id}",
        json={"title": "精通 FastAPI", "status": "done", "priority": "low"},
    )
    assert resp.status_code == 200
    updated = resp.json()
    assert updated["title"] == "精通 FastAPI"
    assert updated["status"] == "done"
    assert updated["priority"] == "low"

    # Delete
    resp = client.delete(f"/tasks/{task_id}")
    assert resp.status_code == 204

    # Verify deleted
    resp = client.get(f"/tasks/{task_id}")
    assert resp.status_code == 404


def test_list_tasks_filter_by_status(client):
    user_id = _create_user(client)

    resp1 = client.post(f"/users/{user_id}/tasks", json={"title": "任务一"})
    resp2 = client.post(f"/users/{user_id}/tasks", json={"title": "任务二"})
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    task1_id = resp1.json()["id"]
    task2_id = resp2.json()["id"]

    # 将任务一标记为 done
    patch_resp = client.patch(f"/tasks/{task1_id}", json={"status": "done"})
    assert patch_resp.status_code == 200

    # 不带筛选条件返回全部
    all_resp = client.get(f"/users/{user_id}/tasks")
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 2

    # 筛选 status=done
    done_resp = client.get(f"/users/{user_id}/tasks", params={"status": "done"})
    assert done_resp.status_code == 200
    done_tasks = done_resp.json()
    assert len(done_tasks) == 1
    assert done_tasks[0]["id"] == task1_id
    assert done_tasks[0]["status"] == "done"

    # 筛选 status=todo
    todo_resp = client.get(f"/users/{user_id}/tasks", params={"status": "todo"})
    assert todo_resp.status_code == 200
    todo_tasks = todo_resp.json()
    assert len(todo_tasks) == 1
    assert todo_tasks[0]["id"] == task2_id
    assert todo_tasks[0]["status"] == "todo"


def test_task_error_branches(client):
    # 给不存在的用户创建待办 -> 404
    resp = client.post("/users/9999/tasks", json={"title": "孤儿待办"})
    assert resp.status_code == 404

    # 标题传纯空格 -> 400
    user_id = _create_user(client)
    resp = client.post(f"/users/{user_id}/tasks", json={"title": "   "})
    assert resp.status_code == 400

    # 更新标题为纯空格 -> 400
    valid_task = client.post(f"/users/{user_id}/tasks", json={"title": "正常标题"})
    assert valid_task.status_code == 201
    task_id = valid_task.json()["id"]
    resp = client.patch(f"/tasks/{task_id}", json={"title": "   "})
    assert resp.status_code == 400

    # 查询 / 删除不存在的待办 -> 404
    assert client.get("/tasks/9999").status_code == 404
    assert client.delete("/tasks/9999").status_code == 404


def test_user_with_tasks_and_cascade_delete(client):
    user_id = _create_user(client)

    t1 = client.post(f"/users/{user_id}/tasks", json={"title": "待办A"}).json()
    t2 = client.post(f"/users/{user_id}/tasks", json={"title": "待办B", "priority": "high"}).json()

    # 关联查询：GET /users/{id} 返回的 tasks 包含所属待办
    user_resp = client.get(f"/users/{user_id}")
    assert user_resp.status_code == 200
    user_data = user_resp.json()
    assert len(user_data["tasks"]) == 2
    returned_ids = {t["id"] for t in user_data["tasks"]}
    returned_titles = {t["title"] for t in user_data["tasks"]}
    assert returned_ids == {t1["id"], t2["id"]}
    assert returned_titles == {"待办A", "待办B"}

    # 删除用户触发级联删除
    del_resp = client.delete(f"/users/{user_id}")
    assert del_resp.status_code == 204

    # 用户及其名下待办均不可再查到
    assert client.get(f"/users/{user_id}").status_code == 404
    assert client.get(f"/tasks/{t1['id']}").status_code == 404
    assert client.get(f"/tasks/{t2['id']}").status_code == 404
