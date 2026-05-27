# FILE:
# scripts/coderabbit_api.py

import os
import json
import subprocess


class CodeRabbitValidator:

    def __init__(
        self,
        gitlab_url,
        token,
        logger
    ):

        self.gitlab_url = gitlab_url.rstrip('/')

        self.token = token.strip()

        self.logger = logger

    # ============================================================
    # RUN SHELL COMMAND
    # ============================================================

    def run_command(self, command):

        self.logger.info(
            f'Running command: {command}'
        )

        result = subprocess.run(

            command,

            shell=True,

            capture_output=True,

            text=True
        )

        if result.returncode != 0:

            self.logger.error(
                result.stderr
            )

            raise Exception(
                result.stderr
            )

        return result.stdout.strip()

    # ============================================================
    # GET TOTAL PROJECTS
    # ============================================================

    def get_total_projects(self):

        command = f'''
curl --silent --head \
--header "PRIVATE-TOKEN: {self.token}" \
"{self.gitlab_url}/api/v4/projects?membership=true"
'''

        output = self.run_command(command)

        total_projects = 0

        for line in output.splitlines():

            if 'x-total:' in line.lower():

                total_projects = int(
                    line.split(':')[1].strip()
                )

                break

        self.logger.success(
            f'Total Projects: {total_projects}'
        )

        return total_projects

    # ============================================================
    # FETCH ALL PROJECTS
    # ============================================================

    def fetch_all_projects(self):

        self.logger.separator(
            'FETCHING ALL PROJECTS'
        )

        all_projects = []

        page = 1

        while True:

            command = f'''
curl --silent \
--header "PRIVATE-TOKEN: {self.token}" \
"{self.gitlab_url}/api/v4/projects?membership=true&per_page=100&page={page}"
'''

            output = self.run_command(command)

            projects = json.loads(output)

            if not projects:

                break

            self.logger.info(
                f'Fetched page {page} '
                f'with {len(projects)} projects'
            )

            all_projects.extend(projects)

            page += 1

        self.logger.success(
            f'Total fetched projects: '
            f'{len(all_projects)}'
        )

        return all_projects

    # ============================================================
    # FETCH PROJECT HOOKS
    # ============================================================

    def fetch_project_hooks(self, project_id):

        command = f'''
curl --silent \
--header "PRIVATE-TOKEN: {self.token}" \
"{self.gitlab_url}/api/v4/projects/{project_id}/hooks"
'''

        output = self.run_command(command)

        try:

            return json.loads(output)

        except Exception:

            return []

    # ============================================================
    # BUILD INVENTORY
    # ============================================================

    def build_inventory(self):

        self.logger.separator(
            'BUILDING CODERABBIT INVENTORY'
        )

        projects = self.fetch_all_projects()

        inventory = []

        for project in projects:

            project_id = project.get('id')

            project_name = project.get(
                'name_with_namespace',
                'UNKNOWN'
            )

            self.logger.info(
                f'Checking hooks for '
                f'project {project_id}'
            )

            hooks = self.fetch_project_hooks(
                project_id
            )

            coderabbit_found = False

            coderabbit_url = None

            for hook in hooks:

                webhook_url = hook.get(
                    'url',
                    ''
                )

                if 'coderabbit.ai' in webhook_url:

                    coderabbit_found = True

                    coderabbit_url = webhook_url

                    break

            inventory.append({

                "project_id":
                    project_id,

                "name_with_namespace":
                    project_name,

                "coderabbit_enabled":
                    coderabbit_found,

                "webhook_url":
                    coderabbit_url
            })

        return inventory

    # ============================================================
    # SAVE INVENTORY
    # ============================================================

    def save_inventory(
        self,
        inventory,
        filename
    ):

        os.makedirs(
            'reports',
            exist_ok=True
        )

        with open(filename, 'w') as f:

            json.dump(
                inventory,
                f,
                indent=4
            )

        full_path = os.path.abspath(
            filename
        )

        self.logger.success(
            f'Inventory saved: {full_path}'
        )

        print("")
        print("=================================")
        print("CODERABBIT JSON CREATED")
        print("=================================")
        print(full_path)
        print("=================================")

    # ============================================================
    # COMPARE INVENTORY
    # ============================================================

    def compare_inventory(

        self,

        before_inventory,

        after_inventory
    ):

        self.logger.separator(
            'COMPARING CODERABBIT INVENTORY'
        )

        after_map = {

            item['project_id']: item
            for item in after_inventory
        }

        missing_projects = []

        for before in before_inventory:

            if before['coderabbit_enabled']:

                project_id = before['project_id']

                after = after_map.get(project_id)

                if not after:

                    missing_projects.append(before)

                    continue

                if not after['coderabbit_enabled']:

                    missing_projects.append(before)

        if not missing_projects:

            self.logger.success(
                'No missing CodeRabbit webhooks found'
            )

            return

        self.logger.warning(
            'Missing CodeRabbit webhooks detected'
        )

        for item in missing_projects:

            self.logger.warning(
                f'''
Project ID:
{item['project_id']}

Project:
{item['name_with_namespace']}

Webhook:
{item['webhook_url']}
'''
            )

        with open(
            'reports/coderabbit_diff.json',
            'w'
        ) as f:

            json.dump(
                missing_projects,
                f,
                indent=4
            )

        self.logger.warning(
            'Diff report created: '
            'reports/coderabbit_diff.json'
        )