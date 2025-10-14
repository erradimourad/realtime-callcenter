from azure.identity import DefaultAzureCredential, ManagedIdentityCredential
import os
from azure.storage.blob.aio import BlobServiceClient


def get_azure_credentials(tenant_id: str | None = None) -> DefaultAzureCredential | ManagedIdentityCredential:
    """
    Get Azure credentials using the appropriate method based on environment.

    In production (Azure Container Apps): Uses ManagedIdentityCredential
    In local development: Uses DefaultAzureCredential (which tries azd CLI, Azure CLI, etc.)

    Args:
        tenant_id: Optional tenant ID (used for logging only)

    Returns:
        Azure credential object
    """
    # Check if we have AZURE_CLIENT_ID environment variable (indicates Managed Identity is available)
    client_id = os.getenv("AZURE_CLIENT_ID")

    if client_id:
        # Running in Azure with Managed Identity
        print(f"Using ManagedIdentityCredential with client_id: {client_id}")
        credentials = ManagedIdentityCredential(client_id=client_id)
    else:
        # Running locally - use DefaultAzureCredential
        print("Using DefaultAzureCredential (local development)")
        credentials = DefaultAzureCredential()

    # Warm up before we start getting requests
    try:
        credentials.get_token("https://cognitiveservices.azure.com/.default")
        print("✓ Azure credentials validated successfully")
    except Exception as e:
        print(f"⚠️ Warning: Could not validate Azure credentials: {e}")
        print("   This is normal if using API keys instead of managed identity")

    return credentials


async def fetch_prompt_from_azure_storage(container_name: str, file_name: str) -> str:
    """
    Fetches a prompt as text from the specified container in Azure Storage.
    """
    connection_string = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
    if not connection_string:
        raise ValueError(
            "Missing 'AZURE_STORAGE_CONNECTION_STRING' environment variable.")

    blob_service_client = BlobServiceClient.from_connection_string(
        connection_string)
    container_client = blob_service_client.get_container_client(container_name)
    blob_client = container_client.get_blob_client(file_name)

    blob_data = await blob_client.download_blob()
    content = await blob_data.readall()
    return content.decode("utf-8")
