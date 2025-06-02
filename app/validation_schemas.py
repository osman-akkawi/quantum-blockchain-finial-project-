# Validation schemas for all API endpoints
SCHEMAS = {
    'create_wallet': {
        'security_level': {
            'type': 'integer',
            'min': 1,
            'max': 5,
            'default': 5
        }
    },
    
    'send_transaction': {
        'from_address': {
            'type': 'string',
            'required': True,
            'regex': '^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$'
        },
        'to_address': {
            'type': 'string',
            'required': True,
            'regex': '^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$'
        },
        'amount': {
            'type': 'float',
            'required': True,
            'min': 0.00000001,
            'max': 21000000
        },
        'fee': {
            'type': 'float',
            'default': 0.0001,
            'min': 0.00001
        },
        'memo': {
            'type': 'string',
            'maxlength': 256,
            'regex': '^[a-zA-Z0-9 .,!?-]*$'
        },
        'private_key': {
            'type': 'string',
            'required': True,
            'minlength': 51,
            'maxlength': 52
        },
        'proofs': {
            'type': 'dict',
            'required': True,
            'schema': {
                '1': {'type': 'string', 'required': True},
                '2': {'type': 'string', 'required': True},
                '3': {'type': 'string', 'required': True},
                '4': {'type': 'string', 'required': True},
                '5': {'type': 'string', 'required': True}
            }
        }
    },
    
    'login': {
        'username': {
            'type': 'string',
            'required': True,
            'minlength': 3,
            'maxlength': 32,
            'regex': '^[a-zA-Z0-9_-]+$'
        },
        'password': {
            'type': 'string',
            'required': True,
            'minlength': 8,
            'maxlength': 128
        },
        'mfa_token': {
            'type': 'string',
            'minlength': 6,
            'maxlength': 10,
            'regex': '^[0-9-]+$'
        }
    }
}