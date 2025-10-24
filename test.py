import requests
import time
import json

# ===== CONFIGURATION =====
SEMAPHORE_URL = "http://192.168.2.92:3000"
API_TOKEN = "q5hza6m8dvi-x3d6rf_rtwson0u_fvjubiulnd9fy_k="
POLL_INTERVAL = 5  # Seconds between status checks
# ========================

headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}


def list_projects():
    url = f"{SEMAPHORE_URL}/api/projects"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        projects = response.json()
        print("Available Projects:")
        for p in projects:
            print(f"ID: {p['id']}, Name: {p['name']}")
        return projects
    else:
        print("Failed to fetch projects:", response.status_code, response.text)
        return []


def list_templates(project_id):
    url = f"{SEMAPHORE_URL}/api/project/{project_id}/templates"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        templates = response.json()
        print(f"\nTemplates for Project ID {project_id}:")
        for t in templates:
            print(f"ID: {t['id']}, Name: {t['name']}")
        return templates
    else:
        print("Failed to fetch templates:", response.status_code, response.text)
        return []


def trigger_template(project_id, template_id):
    # Based on the successful test, use the working endpoint
    url = f"{SEMAPHORE_URL}/api/project/{project_id}/tasks"
    payload = {"template_id": template_id}
    
    print(f"\nTriggering template {template_id} on project {project_id}...")
    response = requests.post(url, headers=headers, json=payload)
    
    if response.status_code == 201:
        task = response.json()
        task_id = task.get("id")
        print(f"✅ Playbook triggered successfully. Task ID: {task_id}")
        print(f"Task Status: {task.get('status')}")
        return task_id
    else:
        print(f"❌ Failed to trigger template: {response.status_code}")
        print(f"Response: {response.text}")
        return None


def monitor_task(project_id, task_id):
    url = f"{SEMAPHORE_URL}/api/project/{project_id}/tasks/{task_id}"
    print(f"\nMonitoring task {task_id}...")
    
    while True:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            task = response.json()
            status = task.get("status")
            print(f"Task {task_id} status: {status}")
            
            if status.lower() in ["success", "failed", "error", "stopped"]:
                return status
        else:
            print("Failed to fetch task status:", response.status_code, response.text)
            break
            
        time.sleep(POLL_INTERVAL)


def get_task_logs(project_id, task_id):
    url = f"{SEMAPHORE_URL}/api/project/{project_id}/tasks/{task_id}/output"
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        print("\n===== TASK LOGS =====")
        print(response.text)
    else:
        print("Failed to fetch task logs:", response.status_code, response.text)


if __name__ == "__main__":
    # Step 1: List projects
    projects = list_projects()
    if not projects:
        exit(1)

    project_id = int(input("\nEnter Project ID to use: "))

    # Step 2: List templates in the selected project
    templates = list_templates(project_id)
    if not templates:
        exit(1)

    template_id = int(input("\nEnter Template ID to run: "))

    # Step 3: Trigger template
    task_id = trigger_template(project_id, template_id)
    if task_id is None:
        exit(1)

    # Step 4: Monitor task until completion
    final_status = monitor_task(project_id, task_id)
    print(f"\n✅ Task completed with status: {final_status}")

    # Step 5: Fetch logs
    get_task_logs(project_id, task_id)
