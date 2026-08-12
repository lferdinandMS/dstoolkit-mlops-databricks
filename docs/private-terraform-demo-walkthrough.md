# Private Terraform backend demo

This is the short customer-facing version.

---

## Demo script

> We’re looking at the private VM path here, not the developer workstation. The key point is that the backend storage is private and only reachable through the approved network route.

> The private IP and the private DNS path are what make this work. They help the Terraform backend reach the Azure Storage account through the trusted environment, which is the relevant part of the architecture for this setup.

> This is useful context for how the deployment is designed, but the customer still needs to do their own validation in their environment if they have not already.

---

## Short version for live narration

> The private IP is important because it enables the backend to resolve and reach the storage account over the private network path. That helps explain how this environment is intended to work. It is a good deployment signal, but they will still need to validate it in their own environment if they haven’t already.
