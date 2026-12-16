from backend import client

if __name__ == "__main__":
    with client() as api:
        for model in api.models.list():
            print(model.name)
