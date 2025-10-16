# Set variables
$ACS_RESOURCE_ID = "/subscriptions/fa8d09bf-b9b7-469d-ab8c-c3a39266139b/resourceGroups/rg-vodafone-sdbx-001/providers/Microsoft.Communication/CommunicationServices/acs-wgjfgaa3gl3d6"
$NGROK_URL = "https://abc123.ngrok-free.app"  # Replace with your actual ngrok URL

# Create Event Grid subscription for incoming calls
az eventgrid event-subscription create `
    --name "local-dev-incoming-calls" `
    --source-resource-id $ACS_RESOURCE_ID `
    --endpoint "${NGROK_URL}/acs/incoming-call" `
    --included-event-types "Microsoft.Communication.IncomingCall"

# Create Event Grid subscription for call events
az eventgrid event-subscription create `
    --name "local-dev-call-events" `
    --source-resource-id $ACS_RESOURCE_ID `
    --endpoint "${NGROK_URL}/acs/call-events" `
    --included-event-types "Microsoft.Communication.CallConnected" "Microsoft.Communication.CallDisconnected" "Microsoft.Communication.CallTransferAccepted" "Microsoft.Communication.CallTransferFailed" "Microsoft.Communication.ParticipantsUpdated"



$ACS_RESOURCE_ID = "/subscriptions/fa8d09bf-b9b7-469d-ab8c-c3a39266139b/resourceGroups/rg-vodafone-sdbx-tf02/providers/Microsoft.Communication/CommunicationServices/acs-egf5hexqhuzr5"
$NGROK_URL = "https://ca-egf5hexqhuzr5.kindrock-441e5d63.switzerlandnorth.azurecontainerapps.io"

az eventgrid event-subscription create `
    --name "tf02-incoming-calls" `
    --source-resource-id $ACS_RESOURCE_ID `
    --endpoint "${NGROK_URL}/acs/incoming-call" `
    --included-event-types "Microsoft.Communication.IncomingCall"
   