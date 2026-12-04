
def test_create_and_get_user(client):
    resp = client.post("/users", json={"name":"张三", "age": 20})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "张三"
    assert data["age"] == 20
    assert isinstance(data["id"], int)

    resp = client.get(f"/users")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert data[0]["name"] == "张三"
    assert data[0]["age"] == 20

def test_get_and_not_found_user(client):
    resp = client.post("/users", json={"name": "张三", "age": 20})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "张三"
    assert data["age"] == 20
    assert isinstance(data["id"], int)

    user_id = data["id"]
    resp = client.get(f"/users/{user_id}")
    assert resp.status_code == 200

    resp = client.get(f"/users/999")
    assert resp.status_code == 404


def test_add_validation_error(client):
    resp = client.post("/users",json={"name": "张三", "age": -5})
    assert resp.status_code == 400

    resp = client.post("/users",json={"name": "张三", "age": "abc" })
    assert resp.status_code == 422

def test_update_user(client):
    resp = client.post("/users", json={"name": "张三", "age": 20})
    user_id = resp.json()["id"]
    resp = client.patch(f"/users/{user_id}",json={"name":"李四"})
    assert resp.status_code == 200
    assert resp.json()["age"] == 20
    assert resp.json()["name"] == "李四"

def test_delete_user(client):
    resp = client.post("/users", json={"name": "张三", "age": 20})
    user_id = resp.json()["id"]

    resp = client.delete(f"/users/{user_id}")
    assert resp.status_code == 204

    resp = client.get(f"/users/{user_id}")
    assert resp.status_code == 404


def test_duplicate_email_returns_400(client):
    res1 = client.post("/users", json={"name": "张三", "email": "dup@example.com"})
    assert res1.status_code == 201

    res2 = client.post("/users", json={"name": "李四", "email": "dup@example.com"})
    assert res2.status_code == 400
    assert "Email already exists" in res2.json()["detail"]


    res3 = client.post("/users", json={"name": "王五", "email": "u3@example.com"})
    u3_id = res3.json()["id"]

    res4 = client.patch(f"/users/{u3_id}", json={"email": "dup@example.com"})
    assert res4.status_code == 400
    assert "Email already exists" in res2.json()["detail"]

