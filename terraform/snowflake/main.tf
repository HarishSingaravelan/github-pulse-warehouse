# Everything the pipeline needs in Snowflake: a small warehouse with a spending cap,
# a database, and a user with only the rights it needs.
#
# Run by an admin, who signs in through the browser (see the README).

terraform {
  required_version = ">= 1.9"
  required_providers {
    snowflake = { source = "snowflakedb/snowflake", version = "~> 2.25" }
  }
}

# Reads its login from SNOWFLAKE_* environment variables.
provider "snowflake" {}

# Stops the warehouse when it has used this many credits in a month.
resource "snowflake_resource_monitor" "cap" {
  name                      = "GITHUB_PULSE_CAP"
  credit_quota              = var.monthly_credits
  notify_triggers           = [50, 80]
  suspend_trigger           = 95
  suspend_immediate_trigger = 100
}

resource "snowflake_warehouse" "xs" {
  name                      = "GITHUB_PULSE_WH"
  warehouse_size            = "XSMALL"
  auto_suspend              = 60 # seconds
  auto_resume               = "true"
  initially_suspended       = true
  enable_query_acceleration = "false" # it adds cost, and this data is small
  resource_monitor          = snowflake_resource_monitor.cap.name
}

resource "snowflake_database" "pulse" {
  name = "GITHUB_PULSE"
}

resource "snowflake_account_role" "pipeline" {
  name = "GITHUB_PULSE_ROLE"
}

# No password: a service user can only sign in with its key.
resource "snowflake_service_user" "pipeline" {
  name              = "GITHUB_PULSE_SVC"
  rsa_public_key    = var.public_key
  default_role      = snowflake_account_role.pipeline.name
  default_warehouse = snowflake_warehouse.xs.name
  timezone          = "UTC"
}

resource "snowflake_grant_account_role" "pipeline_user" {
  role_name = snowflake_account_role.pipeline.name
  user_name = snowflake_service_user.pipeline.name
}

# So that an admin can also see what the pipeline creates.
resource "snowflake_grant_account_role" "pipeline_sysadmin" {
  role_name        = snowflake_account_role.pipeline.name
  parent_role_name = "SYSADMIN"
}

resource "snowflake_grant_privileges_to_account_role" "warehouse" {
  account_role_name = snowflake_account_role.pipeline.name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.xs.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "database" {
  account_role_name = snowflake_account_role.pipeline.name
  privileges        = ["USAGE", "CREATE SCHEMA"]
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.pulse.name
  }
}
