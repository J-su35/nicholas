import secrets
import string

def generate_conversation_id(prefix: str = "conv-") -> str:
    """
    Generates a random 8-character string combined with a prefix for testing purposes.
    """
    # Define the eligible character pool: alphanumeric characters (a-z, A-Z, 0-9)
    alphabet = string.ascii_letters + string.digits

    # Randomly select characters 8 times and join them into a unified string token
    random_units = "".join(secrets.choice(alphabet) for _ in range(8))

    # Concatenate the specified prefix prefix with the generated random string block
    return f"{prefix}{random_units}"