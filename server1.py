# ==== SERVER.PY (runs on the computer to be controlled) ====

# server.py
import socket
import subprocess
import os
import platform
import pyautogui
import io
import base64
from PIL import Image
import psutil
import json
import time
import sys
import shutil

class RemoteAccessServer:
    def __init__(self, host='0.0.0.0', port=4444):
        self.host = host
        self.port = port
        self.server_socket = None
        self.client_socket = None
        self.buffer_size = 8192  # Increased buffer size
        
    def start(self):
        """Start the server and listen for connections"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(1)
            print(f"[*] Listening on {self.host}:{self.port}")
            
            self.client_socket, address = self.server_socket.accept()
            print(f"[+] Connection from {address[0]}:{address[1]}")
            
            self.handle_connection()
        except Exception as e:
            print(f"[!] Error: {e}")
        finally:
            self.cleanup()
    
    def handle_connection(self):
        """Handle the remote connection and commands"""
        while True:
            try:
                # Receive command
                command = self.client_socket.recv(1024).decode('utf-8')
                if not command:
                    break
                
                print(f"[*] Received command: {command}")
                
                # Process commands
                if command.startswith("cmd:"):
                    # Execute shell command
                    cmd = command[4:]
                    output = self.execute_command(cmd)
                    self.send_data(output.encode('utf-8'))
                
                elif command == "screenshot":
                    # Take screenshot
                    screenshot_data = self.take_screenshot()
                    self.send_data(screenshot_data)
                
                elif command == "sysinfo":
                    # Get system information
                    sysinfo = self.get_system_info()
                    self.send_data(sysinfo.encode('utf-8'))
                
                elif command == "processes":
                    # List running processes
                    processes = self.list_processes()
                    self.send_data(processes.encode('utf-8'))
                
                elif command.startswith("browse:"):
                    # Browse directory
                    path = command[7:]
                    directory_content = self.browse_directory(path)
                    self.send_data(directory_content.encode('utf-8'))
                
                elif command.startswith("listall:"):
                    # List all files recursively
                    path = command[8:]
                    all_files = self.list_all_files(path)
                    self.send_data(all_files.encode('utf-8'))
                
                elif command.startswith("download:"):
                    # Send file to client
                    filepath = command[9:]
                    self.send_file(filepath)
                
                elif command.startswith("createfile:"):
                    # Create new file
                    parts = command[11:].split(":", 1)
                    if len(parts) == 2:
                        filepath, encoded_content = parts
                        result = self.create_file(filepath, encoded_content)
                        self.send_data(result.encode('utf-8'))
                    else:
                        self.send_data(b"Error: Invalid createfile command format")
                
                elif command.startswith("updatefile:"):
                    # Update existing file
                    parts = command[11:].split(":", 1)
                    if len(parts) == 2:
                        filepath, encoded_content = parts
                        result = self.update_file(filepath, encoded_content)
                        self.send_data(result.encode('utf-8'))
                    else:
                        self.send_data(b"Error: Invalid updatefile command format")
                
                elif command.startswith("deletefile:"):
                    # Delete file
                    filepath = command[11:]
                    result = self.delete_file(filepath)
                    self.send_data(result.encode('utf-8'))
                
                elif command.startswith("readfile:"):
                    # Read file contents
                    filepath = command[9:]
                    result = self.read_file(filepath)
                    self.send_data(result.encode('utf-8'))
                
                elif command == "netinfo":
                    # Get network information
                    netinfo = self.get_network_info()
                    self.send_data(netinfo.encode('utf-8'))
                
                elif command == "hardware":
                    # Get hardware information
                    hardware = self.get_hardware_info()
                    self.send_data(hardware.encode('utf-8'))
                
                elif command.startswith("keypress:"):
                    # Simulate keypress
                    key = command[9:]
                    result = self.simulate_keypress(key)
                    self.send_data(result.encode('utf-8'))
                
                elif command == "exit":
                    # Exit the connection
                    break
                
                else:
                    self.send_data(b"Invalid command")
            
            except Exception as e:
                print(f"[!] Error handling command: {str(e)}")
                self.send_data(f"Error: {str(e)}".encode('utf-8'))
                continue
    
    def send_data(self, data):
        """Send data with size header for reliable transmission"""
        try:
            # Send data size as 4-byte integer
            data_size = len(data)
            self.client_socket.send(data_size.to_bytes(4, byteorder='big'))
            
            # Send actual data
            self.client_socket.sendall(data)
        except Exception as e:
            print(f"[!] Error sending data: {e}")
    
    def execute_command(self, command):
        """Execute a system command and return the output"""
        try:
            output = subprocess.check_output(
                command, 
                shell=True, 
                stderr=subprocess.STDOUT,
                universal_newlines=True
            )
            return output if output else "Command executed successfully (no output)"
        except subprocess.CalledProcessError as e:
            return f"Error executing command: {e.output}"
    
    def take_screenshot(self):
        """Capture screenshot and return it as base64 encoded data"""
        try:
            # Take screenshot
            screenshot = pyautogui.screenshot()
            
            # Convert to bytes
            img_byte_arr = io.BytesIO()
            screenshot.save(img_byte_arr, format='PNG', compress_level=5)  # Reduced compression for reliability
            img_bytes = img_byte_arr.getvalue()
            
            # Encode to base64
            b64_bytes = base64.b64encode(img_bytes)
            
            # Add header to identify as image data
            return b"IMAGE:" + b64_bytes
        except Exception as e:
            return f"Error taking screenshot: {str(e)}".encode('utf-8')
    
    def get_system_info(self):
        """Get system information"""
        try:
            boot_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(psutil.boot_time()))
            system_info = f"""
System Information:
------------------
OS: {platform.system()} {platform.version()}
OS Release: {platform.release()}
Architecture: {platform.architecture()[0]}
Machine: {platform.machine()}
Processor: {platform.processor()}
Hostname: {platform.node()}
Username: {os.getlogin()}
Boot Time: {boot_time}
CPU Cores: {psutil.cpu_count(logical=False)} (Physical), {psutil.cpu_count(logical=True)} (Logical)
CPU Usage: {psutil.cpu_percent()}%
Memory: {self.get_size(psutil.virtual_memory().total)} (Total), {self.get_size(psutil.virtual_memory().available)} (Available)
Disk Usage: {self.get_size(psutil.disk_usage('/').total)} (Total), {self.get_size(psutil.disk_usage('/').free)} (Free)
"""
            return system_info
        except Exception as e:
            return f"Error getting system info: {str(e)}"
    
    def get_size(self, bytes_value, suffix="B"):
        """Convert bytes to human readable format"""
        factor = 1024
        for unit in ["", "K", "M", "G", "T", "P"]:
            if bytes_value < factor:
                return f"{bytes_value:.2f}{unit}{suffix}"
            bytes_value /= factor
    
    def list_processes(self):
        """List running processes"""
        processes = "Running Processes:\n"
        processes += "{:<8} {:<20} {:<10} {:<10}\n".format("PID", "NAME", "CPU%", "MEM%")
        processes += "-" * 60 + "\n"
        
        for proc in sorted(psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']), 
                          key=lambda x: x.info['cpu_percent'], 
                          reverse=True)[:30]:  # Top 30 CPU consuming processes
            try:
                processes += "{:<8} {:<20} {:<10.2f} {:<10.2f}\n".format(
                    proc.info['pid'], 
                    proc.info['name'][:19], 
                    proc.info['cpu_percent'], 
                    proc.info['memory_percent']
                )
            except:
                pass
        
        return processes
    
    def browse_directory(self, path="."):
        """Browse directory and list files/folders"""
        if not path:
            path = "."
            
        try:
            items = os.listdir(path)
            result = f"Directory listing of {os.path.abspath(path)}:\n"
            result += "-" * 80 + "\n"
            result += "{:<50} {:<10} {:<20}\n".format("NAME", "TYPE", "SIZE")
            result += "-" * 80 + "\n"
            
            # Add parent directory
            if os.path.abspath(path) != os.path.abspath(os.path.dirname(os.path.abspath(path))):
                result += "{:<50} {:<10} {:<20}\n".format("..", "DIR", "")
            
            for item in sorted(items):
                full_path = os.path.join(path, item)
                if os.path.isdir(full_path):
                    result += "{:<50} {:<10} {:<20}\n".format(item, "DIR", "")
                else:
                    size = self.get_size(os.path.getsize(full_path))
                    result += "{:<50} {:<10} {:<20}\n".format(item, "FILE", size)
            
            return result
        except Exception as e:
            return f"Error browsing directory: {str(e)}"
    
    def send_file(self, filepath):
        """Send file to client"""
        try:
            if not os.path.isfile(filepath):
                return self.send_data(f"Error: File not found - {filepath}".encode('utf-8'))
            
            with open(filepath, "rb") as f:
                file_data = f.read()
            
            # Send file data with special prefix to identify it
            self.send_data(b"FILE:" + file_data)
            
        except Exception as e:
            self.send_data(f"Error sending file: {str(e)}".encode('utf-8'))
    
    def get_network_info(self):
        """Get network information"""
        try:
            net_info = "Network Information:\n"
            net_info += "-" * 80 + "\n"
            net_info += "{:<20} {:<20} {:<20} {:<20}\n".format("INTERFACE", "IP ADDRESS", "NETMASK", "BYTES SENT/RECV")
            net_info += "-" * 80 + "\n"
            
            for interface_name, interface_addresses in psutil.net_if_addrs().items():
                for address in interface_addresses:
                    if address.family == socket.AF_INET:  # IPv4
                        ip_address = address.address
                        netmask = address.netmask
                        
                        # Get network stats
                        stats = psutil.net_io_counters(pernic=True).get(interface_name)
                        if stats:
                            sent = self.get_size(stats.bytes_sent)
                            recv = self.get_size(stats.bytes_recv)
                            net_stats = f"{sent}/{recv}"
                        else:
                            net_stats = "N/A"
                            
                        net_info += "{:<20} {:<20} {:<20} {:<20}\n".format(
                            interface_name, ip_address, netmask if netmask else "N/A", net_stats
                        )
            
            return net_info
        except Exception as e:
            return f"Error getting network info: {str(e)}"
    
    def get_hardware_info(self):
        """Get hardware information"""
        try:
            hardware_info = "Hardware Information:\n"
            hardware_info += "-" * 80 + "\n"
            
            # CPU Information
            hardware_info += "CPU Information:\n"
            hardware_info += f"  Physical cores: {psutil.cpu_count(logical=False)}\n"
            hardware_info += f"  Total cores: {psutil.cpu_count(logical=True)}\n"
            hardware_info += f"  CPU Frequency: {psutil.cpu_freq().current:.2f}Mhz\n" if psutil.cpu_freq() else "  CPU Frequency: N/A\n"
            hardware_info += f"  CPU Usage: {psutil.cpu_percent()}%\n\n"
            
            # Memory Information
            svmem = psutil.virtual_memory()
            hardware_info += "Memory Information:\n"
            hardware_info += f"  Total: {self.get_size(svmem.total)}\n"
            hardware_info += f"  Available: {self.get_size(svmem.available)}\n"
            hardware_info += f"  Used: {self.get_size(svmem.used)} ({svmem.percent}%)\n\n"
            
            # Disk Information
            hardware_info += "Disk Information:\n"
            partitions = psutil.disk_partitions()
            for partition in partitions:
                try:
                    partition_usage = psutil.disk_usage(partition.mountpoint)
                    hardware_info += f"  Device: {partition.device}\n"
                    hardware_info += f"  Mountpoint: {partition.mountpoint}\n"
                    hardware_info += f"  File system type: {partition.fstype}\n"
                    hardware_info += f"  Total Size: {self.get_size(partition_usage.total)}\n"
                    hardware_info += f"  Used: {self.get_size(partition_usage.used)} ({partition_usage.percent}%)\n"
                    hardware_info += f"  Free: {self.get_size(partition_usage.free)}\n\n"
                except:
                    # Some partitions may not be accessible
                    pass
            
            return hardware_info
        except Exception as e:
            return f"Error getting hardware info: {str(e)}"
    
    def simulate_keypress(self, key):
        """Simulate keyboard keypress"""
        try:
            # Check for special key combinations
            if "+" in key:
                keys = key.split("+")
                pyautogui.hotkey(*keys)
                return f"Simulated key combination: {key}"
            else:
                pyautogui.press(key)
                return f"Simulated keypress: {key}"
        except Exception as e:
            return f"Error simulating keypress: {str(e)}"
    
    def cleanup(self):
        """Close sockets and clean up resources"""
        if self.client_socket:
            self.client_socket.close()
        if self.server_socket:
            self.server_socket.close()
        print("[*] Server stopped")

    def list_all_files(self, path="."):
        """Recursively list all files in a directory"""
        if not path:
            path = "."
        
        try:
            result = f"Recursive file listing of {os.path.abspath(path)}:\n"
            result += "-" * 80 + "\n"
            
            for root, dirs, files in os.walk(path):
                level = root.replace(path, '').count(os.sep)
                indent = ' ' * 2 * level
                result += f"{indent}{os.path.basename(root)}/\n"
                sub_indent = ' ' * 2 * (level + 1)
                for file in files:
                    file_path = os.path.join(root, file)
                    try:
                        size = self.get_size(os.path.getsize(file_path))
                        result += f"{sub_indent}{file} ({size})\n"
                    except:
                        result += f"{sub_indent}{file} (access denied)\n"
            
            return result
        except Exception as e:
            return f"Error listing files: {str(e)}"
    
    def create_file(self, filepath, encoded_content):
        """Create a new file with the given content"""
        try:
            # Decode base64 content
            content = base64.b64decode(encoded_content).decode('utf-8')
            
            # Check if file already exists
            if os.path.exists(filepath):
                return f"Error: File already exists - {filepath}"
            
            # Create directory if it doesn't exist
            directory = os.path.dirname(filepath)
            if directory and not os.path.exists(directory):
                os.makedirs(directory)
            
            # Write content to file
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return f"File created successfully: {filepath} ({len(content)} characters)"
        except Exception as e:
            return f"Error creating file: {str(e)}"
    
    def update_file(self, filepath, encoded_content):
        """Update an existing file with new content"""
        try:
            # Decode base64 content
            content = base64.b64decode(encoded_content).decode('utf-8')
            
            # Check if file exists
            if not os.path.exists(filepath):
                return f"Error: File not found - {filepath}"
            
            # Backup original file
            backup_path = filepath + ".backup"
            shutil.copy2(filepath, backup_path)
            
            # Write new content
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return f"File updated successfully: {filepath} ({len(content)} characters)\nBackup created: {backup_path}"
        except Exception as e:
            return f"Error updating file: {str(e)}"
    
    def delete_file(self, filepath):
        """Delete a file"""
        try:
            if not os.path.exists(filepath):
                return f"Error: File not found - {filepath}"
            
            if os.path.isdir(filepath):
                return f"Error: Path is a directory, not a file - {filepath}"
            
            os.remove(filepath)
            return f"File deleted successfully: {filepath}"
        except Exception as e:
            return f"Error deleting file: {str(e)}"
    
    def read_file(self, filepath):
        """Read and return file contents"""
        try:
            if not os.path.exists(filepath):
                return f"Error: File not found - {filepath}"
            
            if os.path.isdir(filepath):
                return f"Error: Path is a directory, not a file - {filepath}"
            
            # Get file info
            size = self.get_size(os.path.getsize(filepath))
            
            # Read file content
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            result = f"File: {filepath}\n"
            result += f"Size: {size}\n"
            result += "-" * 80 + "\n"
            result += content
            result += "\n" + "-" * 80
            
            return result
        except Exception as e:
            return f"Error reading file: {str(e)}"

if __name__ == "__main__":
    print("Starting Enhanced Remote Access Server - FOR EDUCATIONAL PURPOSES ONLY")
    print("WARNING: Running this allows remote access to your computer")
    server = RemoteAccessServer()
    server.start()
