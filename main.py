from fastapi import FastAPI

app = FastAPI()

@app.get('/')
def hello_wold():
    return {'Hello': 'World'}
