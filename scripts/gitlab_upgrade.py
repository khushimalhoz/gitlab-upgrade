#!/usr/bin/env python3

import argparse
import json
import time
import re
import paramiko
import boto3
from datetime import datetime
from pathlib import Path

from logger import Logger
from validations import PRECHECKS
from validations import TABLE_ROW_COUNT_QUERY
from validations import TABLE_SIZE_QUERY

# ============================================================
# LOGGER
# ============================================================

logger = Logger(
    log_file='logs/gitlab_upgrade.log'
)

# ============================================================
# ARGUMENTS
# ============================================================

parser = argparse.ArgumentParser()

parser.add_argument(
    '--host',
    required=True
)

parser.add_argument(
    '--target-version',
    required=True
)

parser.add_argument(
    '--environment',
    required=True
)

args = parser.parse_args()

# ============================================================
# SSH CONNECTION
# ============================================================

logger.separator('PHASE 1 - SSH CONNECTION')

ssh = paramiko.SSHClient()

ssh.set_missing_host_key_policy(
    paramiko.AutoAddPolicy()
)

logger.info(
    f'Connecting to {args.host}'
)

ssh.connect(
    hostname=args.host,
    username='ec2-user',
    key_filename='/home/jenkins/key.pem',
    timeout=30
)

logger.success(
    'SSH connection established'
)

# ============================================================
# COMMAND EXECUTOR
# ============================================================

def run_command(command):

    logger.info(f'ℹ️  Running: {command}')

    stdin, stdout, stderr = ssh.exec_command(command)

    exit_code = stdout.channel.recv_exit_status()

    output = stdout.read().decode().strip()

    error = stderr.read().decode().strip()

    if exit_code != 0:

        logger.error(f'❌ {error}')

        raise Exception(error)

    logger.success(f'✅ {output}')

    return output

# ============================================================
# HELPERS
# ============================================================

def save_report(filename, data):

    Path('reports').mkdir(
        parents=True,
        exist_ok=True
    )

    with open(filename, 'w') as f:
        f.write(data)

def compare_data(before, after, label):

    logger.separator(f'{label} COMPARISON')

    if before == after:

        logger.success(
            f'{label} matched successfully'
        )

    else:

        logger.warning(
            f'{label} mismatch detected'
        )

        logger.warning('BEFORE:')
        logger.warning(before)

        logger.warning('AFTER:')
        logger.warning(after)

def create_production_ami_backup():

    logger.separator(
        'PHASE 4 - PRODUCTION AMI BACKUP'
    )

    try:

        version_cmd = """
sudo gitlab-rake gitlab:env:info \
| grep Version \
| awk '{print $2}'
"""

        current_version = run_command(
            version_cmd
        ).strip()

        logger.info(
            f'Current GitLab Version: '
            f'{current_version}'
        )

        ec2 = boto3.client(
            'ec2',
            region_name='ap-south-1'
        )

        logger.info(
            f'Finding EC2 instance for IP: '
            f'{args.host}'
        )

        response = ec2.describe_instances(

            Filters=[
                {
                    'Name': 'private-ip-address',
                    'Values': [args.host]
                }
            ]
        )

        reservations = response.get(
            'Reservations',
            []
        )

        if not reservations:

            raise Exception(
                f'No EC2 instance found '
                f'for IP: {args.host}'
            )

        instance = reservations[0][
            'Instances'
        ][0]

        instance_id = instance['InstanceId']

        logger.success(
            f'Instance ID: {instance_id}'
        )

        today = datetime.now().strftime(
            "%Y%m%d"
        )

        ami_name = (
            f'gitlab-{current_version}-{today}'
        )

        logger.info(
            f'Creating AMI: {ami_name}'
        )

        create_response = ec2.create_image(

            InstanceId=instance_id,

            Name=ami_name,

            Description=(
                'Automated GitLab '
                'Production Backup'
            ),

            NoReboot=True
        )

        ami_id = create_response[
            'ImageId'
        ]

        logger.success(
            f'AMI creation started: '
            f'{ami_id}'
        )

        logger.info(
            'Waiting for AMI availability'
        )

        waiter = ec2.get_waiter(
            'image_available'
        )

        waiter.wait(
            ImageIds=[ami_id]
        )

        logger.success(
            f'AMI available: {ami_id}'
        )

        report = f'''
AMI NAME:
{ami_name}

AMI ID:
{ami_id}

INSTANCE ID:
{instance_id}

GITLAB VERSION:
{current_version}
'''

        with open(
            'reports/production_ami.txt',
            'w'
        ) as f:

            f.write(report)

        logger.success(
            'AMI report saved: '
            'reports/production_ami.txt'
        )

        return ami_id

    except Exception as e:

        logger.error(
            f'AMI creation failed: {str(e)}'
        )

        raise



# ============================================================
# MAIN EXECUTION
# ============================================================

try:

    # ========================================================
    # PRECHECKS
    # ========================================================

    logger.separator('PHASE 2 - PRECHECK VALIDATION')

    precheck_results = {}

    for name, command in PRECHECKS.items():

        logger.info(
            f'Executing precheck: {name}'
        )

        output = run_command(command)

        precheck_results[name] = output

    save_report(
        'reports/prechecks.json',
        json.dumps(
            precheck_results,
            indent=4
        )
    )

    logger.success(
        'Prechecks completed'
    )

    # ========================================================
    # DATABASE VALIDATION BEFORE
    # ========================================================

    logger.separator(
        'PHASE 3 - DATABASE VALIDATION BEFORE UPGRADE'
    )

    row_query = (
        "sudo gitlab-psql -d gitlabhq_production "
        f"-c \"{TABLE_ROW_COUNT_QUERY}\""
    )

    size_query = (
        "sudo gitlab-psql -d gitlabhq_production "
        f"-c \"{TABLE_SIZE_QUERY}\""
    )

    before_rows = run_command(row_query)

    before_sizes = run_command(size_query)

    save_report(
        'reports/db_rows_before.txt',
        before_rows
    )

    save_report(
        'reports/db_sizes_before.txt',
        before_sizes
    )

    logger.success(
        'Database before-upgrade validation completed'
    )

    # ========================================================
    # PRODUCTION AMI BACKUP
    # ========================================================

    if args.environment == 'production':

        logger.separator(
            'PHASE 4 - PRODUCTION AMI BACKUP'
        )

        logger.warning(
            'Production AMI backup placeholder'
        )

    # ========================================================
    # ENABLE MAINTENANCE MODE
    # ========================================================

    logger.separator(
        'PHASE 5 - ENABLE MAINTENANCE MODE'
    )

    run_command(
        "sudo gitlab-rails runner "
        "\"ApplicationSetting.current.update!(maintenance_mode: true)\""
    )

    logger.success(
        'Maintenance mode enabled'
    )

    # ========================================================
    # STOP SERVICES
    # ========================================================

    logger.separator(
        'PHASE 6 - STOP SERVICES'
    )

    run_command(
        'sudo gitlab-ctl stop puma'
    )

    run_command(
        'sudo gitlab-ctl stop sidekiq'
    )

    logger.success(
        'Puma and Sidekiq stopped'
    )

    # ========================================================
    # PACKAGE CACHE
    # ========================================================

    logger.separator(
        'PHASE 7 - PACKAGE CACHE'
    )

    try:

        run_command(
            'sudo dnf makecache'
        )

    except Exception as e:

        logger.warning(
            f'dnf makecache warning: {str(e)}'
        )

    # ========================================================
    # GITLAB VERSION VALIDATION
    # ========================================================

    logger.separator(
        'PHASE 8 - GITLAB VERSION VALIDATION'
    )

    target_version = args.target_version.strip()

    if not re.match(r'^\d+\.\d+\.\d+$', target_version):

        raise Exception(
            f'Invalid GitLab version format: {target_version}'
        )

    logger.success(
        f'Validated GitLab version: {target_version}'
    )

    # ========================================================
    # GITLAB PACKAGE VALIDATION
    # ========================================================

    logger.separator(
        'PHASE 9 - GITLAB PACKAGE VALIDATION'
    )

    logger.info(
        'Checking available GitLab CE versions'
    )

    available_versions = run_command(
        'sudo dnf list --showduplicates gitlab-ce'
    )

    if target_version not in available_versions:

        raise Exception(
            f'GitLab CE version {target_version} not available in repository'
        )

    logger.success(
        f'GitLab CE version {target_version} available'
    )

    # ========================================================
    # GITLAB UPGRADE
    # ========================================================

    logger.separator(
        'PHASE 10 - GITLAB UPGRADE'
    )

    install_cmd = (
        f'sudo dnf -y install gitlab-ce-{target_version}'
    )

    logger.info(
        f'Install Command: {install_cmd}'
    )

    logger.warning(
        'ONLY GITLAB CE PACKAGE WILL BE INSTALLED'
    )

    run_command(install_cmd)

    logger.success(
        f'GitLab upgraded to {target_version}'
    )

    # ========================================================
    # GITLAB RECONFIGURE
    # ========================================================

    logger.separator(
        'PHASE 11 - GITLAB RECONFIGURE'
    )

    run_command(
        'sudo gitlab-ctl reconfigure'
    )

    logger.success(
        'GitLab reconfigured'
    )

    # ========================================================
    # RESTART SERVICES
    # ========================================================

    logger.separator(
        'PHASE 12 - START SERVICES'
    )

    run_command(
        'sudo gitlab-ctl restart'
    )

    logger.success(
        'GitLab services restarted'
    )

    logger.info(
        'Waiting 60 seconds for stabilization'
    )

    time.sleep(60)

    # ========================================================
    # POSTCHECKS
    # ========================================================

    logger.separator(
        'PHASE 13 - POSTCHECK VALIDATION'
    )

    postcheck_results = {}

    for name, command in PRECHECKS.items():

        logger.info(
            f'Executing postcheck: {name}'
        )

        output = run_command(command)

        postcheck_results[name] = output

    save_report(
        'reports/postchecks.json',
        json.dumps(
            postcheck_results,
            indent=4
        )
    )

    logger.success(
        'Postchecks completed'
    )

    # ========================================================
    # DATABASE VALIDATION AFTER
    # ========================================================

    logger.separator(
        'PHASE 14 - DATABASE VALIDATION AFTER UPGRADE'
    )

    after_rows = run_command(row_query)

    after_sizes = run_command(size_query)

    save_report(
        'reports/db_rows_after.txt',
        after_rows
    )

    save_report(
        'reports/db_sizes_after.txt',
        after_sizes
    )

    logger.success(
        'Database post-upgrade validation completed'
    )

    # ========================================================
    # DATABASE COMPARISON
    # ========================================================

    logger.separator(
        'PHASE 15 - DATABASE COMPARISON'
    )

    compare_data(
        before_rows,
        after_rows,
        'Database row count'
    )

    compare_data(
        before_sizes,
        after_sizes,
        'Database table size'
    )

    # ========================================================
    # VERSION VALIDATION
    # ========================================================

    logger.separator(
        'PHASE 16 - VERSION VALIDATION'
    )

    version_output = run_command(
        'sudo gitlab-rake gitlab:env:info | grep Version'
    )

    logger.success(
        f'Installed Version: {version_output}'
    )

    # ========================================================
    # COMPLETE
    # ========================================================

    logger.separator(
        'UPGRADE COMPLETED SUCCESSFULLY'
    )

    logger.success(
        'GitLab CE upgrade automation completed'
    )

except Exception as e:

    logger.separator(
        'UPGRADE FAILED'
    )

    logger.error(
        f'Upgrade failed: {str(e)}'
    )

    raise

finally:

    logger.separator(
        'RECOVERY ACTIONS'
    )

    try:

        run_command(
            'sudo gitlab-ctl start puma'
        )

        logger.success(
            'Puma started'
        )

    except Exception as e:

        logger.warning(
            f'Unable to start puma: {str(e)}'
        )

    try:

        run_command(
            'sudo gitlab-ctl start sidekiq'
        )

        logger.success(
            'Sidekiq started'
        )

    except Exception as e:

        logger.warning(
            f'Unable to start sidekiq: {str(e)}'
        )

    try:

        run_command(
            "sudo gitlab-rails runner "
            "\"ApplicationSetting.current.update!(maintenance_mode: false)\""
        )

        logger.success(
            'Maintenance mode disabled'
        )

    except Exception as e:

        logger.warning(
            f'Unable to disable maintenance mode: {str(e)}'
        )

    ssh.close()

    logger.info(
        'SSH session closed'
    )