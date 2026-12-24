variable "public_key" {
  type        = string
  description = "Public half of the pipeline user's key, without the BEGIN and END lines."
}

variable "monthly_credits" {
  type        = number
  default     = 10
  description = "The warehouse is stopped when it has used this many credits in a month."
}
