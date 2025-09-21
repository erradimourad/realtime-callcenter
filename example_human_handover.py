"""
Example integration of the human handover functionality with the Real-Time API.
This shows how to register and use the talk_to_human tool.
"""

import asyncio
from azure.communication.callautomation.aio import CallAutomationClient

from src.app.backend.acs import AcsCaller
from src.app.backend.tools.human_handover import create_human_handover_tool
from src.app.config import auto_load_config


async def setup_call_center_with_handover():
    """
    Example setup showing how to initialize the call center with human handover support.
    """
    # Load configuration
    try:
        config = auto_load_config()
        print("✅ Configuration loaded successfully")
        print(f"   - Bot Company: {config.conversation.bot_company}")
        print(f"   - Bot Name: {config.conversation.bot_name}")
        print(f"   - Agent Phone: {config.conversation.agent_phone_number}")
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return None
    
    # Initialize ACS caller with handover support
    acs_caller = AcsCaller(
        source_number=config.conversation.bot_phone_number,
        acs_connection_string=config.acs_connection_string,
        acs_callback_path=config.acs_callback_url,
        acs_media_streaming_websocket_path=config.acs_media_streaming_url,
    )
    
    # Get the handover tool for integration with Real-Time API
    handover_tool = acs_caller.get_handover_tool()
    
    print("✅ Call center initialized with human handover support")
    print(f"   - Tool schema: {handover_tool.get_tool_schema()}")
    
    return acs_caller, handover_tool


def get_openai_tools_schema():
    """
    Example of how to get the OpenAI function calling schema for the human handover tool.
    Add this to your Real-Time API tools configuration.
    """
    # This would be used in your Real-Time API setup
    tools_schema = [
        {
            "type": "function",
            "function": {
                "name": "talk_to_human",
                "description": "Transfer the customer to a human agent when they request to speak with a person or when the assistant cannot help further",
                "parameters": {
                    "type": "object", 
                    "properties": {},
                    "required": []
                }
            }
        }
    ]
    
    return tools_schema


async def handle_function_call(function_name: str, arguments: dict, acs_caller: AcsCaller):
    """
    Example handler for Real-Time API function calls.
    
    Args:
        function_name: Name of the function being called
        arguments: Function arguments (usually empty for talk_to_human)
        acs_caller: ACS caller instance with handover support
        
    Returns:
        dict: Result to send back to Real-Time API
    """
    if function_name == "talk_to_human":
        try:
            # Get the handover tool
            handover_tool = acs_caller.get_handover_tool()
            
            # Execute the transfer
            result = await handover_tool.talk_to_human()
            
            return {
                "success": True,
                "message": result.text,
                "action": "transfer_initiated"
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"Transfer failed: {str(e)}",
                "action": "transfer_failed"
            }
    
    return {
        "success": False,
        "message": f"Unknown function: {function_name}",
        "action": "error"
    }


async def main():
    """
    Example main function showing the complete setup.
    """
    print("🔧 Setting up call center with human handover...")
    
    # Setup
    result = await setup_call_center_with_handover()
    if not result:
        return
    
    acs_caller, handover_tool = result
    
    # Show tools configuration
    print("\n📋 OpenAI Tools Configuration:")
    tools = get_openai_tools_schema()
    for tool in tools:
        print(f"   - {tool['function']['name']}: {tool['function']['description']}")
    
    print("\n✅ Setup complete! You can now:")
    print("   1. Configure your Real-Time API with the tools schema above")
    print("   2. Handle 'talk_to_human' function calls using handle_function_call()")
    print("   3. Test the transfer functionality with real phone numbers")
    
    print("\n📝 Next steps for deployment:")
    print("   1. Copy config.example.yaml to config.yaml")
    print("   2. Update config.yaml with your actual phone numbers and ACS settings")
    print("   3. Deploy your application to Azure")
    print("   4. Test the transfer flow end-to-end")


if __name__ == "__main__":
    asyncio.run(main())
