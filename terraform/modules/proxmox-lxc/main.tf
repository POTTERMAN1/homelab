resource "proxmox_virtual_environment_container" "lxc" {

  description  = var.description
  node_name    = var.node_name
  tags         = var.tags
  pool_id      = var.pool_id
  vm_id        = var.vm_id
  unprivileged = var.unprivileged

  lifecycle {
    ignore_changes = [
      initialization[0].user_account,
      operating_system[0].template_file_id,
      pool_id,
    ]
  }


  operating_system {
    template_file_id = var.template_file_id
    type             = var.type
  }

  features {
    nesting = var.nesting
  }

  cpu {
    cores = var.cores
  }

  disk {
    datastore_id = var.datastore_id
    size         = var.size
  }
  initialization {
    dns {
      servers = var.servers
    }
    hostname = var.hostname
    ip_config {
      ipv4 {
        address = var.ipv4_address
        gateway = var.ipv4_gateway
      }
    }
    user_account {
      keys     = var.keys
      password = var.password
    }
  }
  memory {
    dedicated = var.dedicated
    swap      = var.swap
  }

  network_interface {
    name     = var.name
    firewall = var.firewall
    bridge   = var.bridge
  }
  dynamic "device_passthrough" {
    for_each = var.device_passthrough
    content {
      path       = device_passthrough.value.path
      mode       = device_passthrough.value.mode
      deny_write = device_passthrough.value.deny_write
      uid        = device_passthrough.value.uid
      gid        = device_passthrough.value.gid
    }
  }
}


