from obsws_python import ReqClient

client = ReqClient(
    host="localhost",
    port=4455,
    password="Robsbeast21"
)

version = client.get_version()
print("Connected to OBS")
print(version)