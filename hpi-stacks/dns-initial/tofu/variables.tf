variable "HPI_TFSTATE_PASSPHRASE" {
  type        = string
  sensitive   = true
}
variable "HPI_DNS_DOMAIN" {
  type        = string
}
variable "HPI_HTTPS_PORT" {
  type        = string
}
variable "HPI_LOCAL_IP_ADDRESS" {
  type        = string
}
variable "HPI_TECHNITIUM_TOKEN" {
  type        = string
  default     = ""
}
