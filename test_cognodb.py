import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

uris = [
    "bolt+s://db-450da688.bravo.databases.cognodb.com:7687",
    "bolt+s://db-a37db957.bravo.databases.cognodb.com:7687"
]
password = os.getenv("COGNODB_PASSWORD")
user = "cognodb"

for uri in uris:
    print(f"\nTesting URI '{uri}' with user '{user}'...")
    try:
        driver = GraphDatabase.driver(uri, auth=(user, password))
        with driver.session() as session:
            result = session.run("RETURN 1 AS result")
            record = result.single()
            print(f"SUCCESS! Connected to {uri}! Result:", record["result"])
        driver.close()
    except Exception as e:
        print(f"Failed to connect to {uri}:", e)
