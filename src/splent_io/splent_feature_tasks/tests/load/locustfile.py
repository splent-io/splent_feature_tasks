from locust import HttpUser, TaskSet, task
from splent_framework.environment.host import get_host_for_locust_testing


class SplentFeatureTasksBehavior(TaskSet):
    def on_start(self):
        self.index()

    @task
    def index(self):
        response = self.client.get("/tareas/")

        if response.status_code != 200:
            print(f"SplentFeatureTasks index failed: {response.status_code}")


class SplentFeatureTasksUser(HttpUser):
    tasks = [SplentFeatureTasksBehavior]
    min_wait = 5000
    max_wait = 9000
    host = get_host_for_locust_testing()
