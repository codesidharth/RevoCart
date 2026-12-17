
from kafka import KafkaProducer
import json


def get_kafka_producer():
    producer = KafkaProducer(
        bootstrap_servers=["localhost:9092"],
        value_serializer=lambda value: json.dumps(value).encode("utf-8"),
        retries=3,
    )

    return producer


def publish_event(topic, event_data):
    producer = get_kafka_producer()

    try:
        producer.send(topic, value=event_data)
        producer.flush()
        print(f"Event published successfully to topic: {topic}")
    finally:
        producer.close()
