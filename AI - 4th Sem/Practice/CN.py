import socket
import struct
import random
import ipaddress

DNS_PORT = 53
TIMEOUT = 5

def validate_domain(domain):
   if not domain or len(domain) > 253:
       return False

   if domain.endswith("."):
       domain = domain[:-1]

   labels = domain.split(".")

   for label in labels:
       if not label or len(label) > 63:
           return False
       if label.startswith("-") or label.endswith("-"):
           return False
       if not all(c.isalnum() or c == "-" for c in label):
           return False

   return True

def encode_domain(domain):
   encoded = b""

   for part in domain.split("."):
       encoded += bytes([len(part)])
       encoded += part.encode("ascii")

   return encoded + b"\x00"

def build_dns_query(domain):
   transaction_id = random.randint(0, 65535)
   flags = 0x0100

   qdcount = 1
   ancount = 0
   nscount = 0
   arcount = 0

   header = struct.pack(
       "!HHHHHH",
       transaction_id,
       flags,
       qdcount,
       ancount,
       nscount,
       arcount
   )

   qname = encode_domain(domain)

   qtype = 1
   qclass = 1

   question = qname + struct.pack("!HH", qtype, qclass)

   return transaction_id, header + question

def decode_name(data, offset):
   labels = []
   original_offset = offset
   jumped = False

   while True:
       if offset >= len(data):
           raise ValueError("Malformed DNS name")

       length = data[offset]

       if length & 0xC0 == 0xC0:
           if offset + 1 >= len(data):
               raise ValueError("Malformed DNS compression pointer")

           pointer = ((length & 0x3F) << 8) | data[offset + 1]

           if not jumped:
               original_offset = offset + 2

           offset = pointer
           jumped = True
           continue

       if length == 0:
           offset += 1
           break

       offset += 1

       if offset + length > len(data):
           raise ValueError("Malformed DNS label")

       labels.append(data[offset:offset + length].decode("ascii"))
       offset += length

   name = ".".join(labels)

   if jumped:
       return name, original_offset

   return name, offset

def parse_flags(flags):
   qr = (flags >> 15) & 1
   aa = (flags >> 10) & 1
   tc = (flags >> 9) & 1
   rd = (flags >> 8) & 1
   ra = (flags >> 7) & 1
   rcode = flags & 0xF

   status_codes = {
       0: "NOERROR",
       1: "FORMERR",
       2: "SERVFAIL",
       3: "NXDOMAIN",
       4: "NOTIMP",
       5: "REFUSED"
   }

   status = status_codes.get(rcode, f"Unknown ({rcode})")

   return qr, aa, tc, rd, ra, rcode, status

def parse_dns_response(data, expected_id):
   if len(data) < 12:
       raise ValueError("Response is too short to contain a DNS header.")

   (
       transaction_id,
       flags,
       qdcount,
       ancount,
       nscount,
       arcount
   ) = struct.unpack("!HHHHHH", data[:12])

   if transaction_id != expected_id:
       raise ValueError("Transaction ID does not match the query.")

   qr, aa, tc, rd, ra, rcode, status = parse_flags(flags)

   print("\n========== DNS RESPONSE ==========")
   print(f"Transaction ID : 0x{transaction_id:04X}")
   print(f"Status         : {status}")
   print(f"QR             : {qr} (Response)")
   print(f"AA             : {aa}")
   print(f"TC             : {tc}")
   print(f"RD             : {rd}")
   print(f"RA             : {ra}")
   print(f"Questions      : {qdcount}")
   print(f"Answers        : {ancount}")

   offset = 12

   for _ in range(qdcount):
       query_name, offset = decode_name(data, offset)

       if offset + 4 > len(data):
           raise ValueError("Malformed question section.")

       qtype, qclass = struct.unpack("!HH", data[offset:offset + 4])
       offset += 4


       print("\n--- Question ---")
       print(f"Query Name      : {query_name}")
       print(f"Query Type      : {qtype} (A)" if qtype == 1
             else f"Query Type      : {qtype}")
       print(f"Query Class     : {qclass} (IN)" if qclass == 1
             else f"Query Class     : {qclass}")


   if rcode != 0:
       print(f"\nDNS query failed with status: {status}")
       return


   if ancount == 0:
       print("\nNo answer records were returned.")
       return


   print("\n--- Answer Records ---")


   ipv4_found = False


   for i in range(ancount):
       name, offset = decode_name(data, offset)


       if offset + 10 > len(data):
           raise ValueError("Malformed answer record.")


       record_type, record_class, ttl, rdlength = struct.unpack(
           "!HHIH", data[offset:offset + 10]
       )


       offset += 10


       if offset + rdlength > len(data):
           raise ValueError("Malformed record data.")


       rdata_offset = offset
       rdata = data[offset:offset + rdlength]
       offset += rdlength


       print(f"\nAnswer #{i + 1}")
       print(f"Name           : {name}")
       print(f"Type           : {record_type}")
       print(f"Class          : {record_class}")
       print(f"TTL            : {ttl} seconds")


       if record_type == 1 and rdlength == 4:
           ip_address = socket.inet_ntoa(rdata)


           print("Record Type    : A")
           print(f"IPv4 Address   : {ip_address}")


           ipv4_found = True


       elif record_type == 5:
           cname, _ = decode_name(data, rdata_offset)


           print("Record Type    : CNAME")
           print(f"CNAME          : {cname}")


       else:
           print(f"RDATA Length   : {rdlength} bytes")


   if not ipv4_found:
       print("\nNo IPv4 A record was present in the answer section.")

def query_dns(domain, dns_server):
   transaction_id, query = build_dns_query(domain)

   sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
   sock.settimeout(TIMEOUT)

   try:
       print("\nSending DNS query...")
       print(f"Domain         : {domain}")
       print(f"DNS Server     : {dns_server}")
       print(f"Port           : {DNS_PORT}")
       print(f"Transaction ID : 0x{transaction_id:04X}")


       sock.sendto(query, (dns_server, DNS_PORT))


       response, address = sock.recvfrom(4096)


       print(f"Response From  : {address[0]}:{address[1]}")
       print(f"Response Size  : {len(response)} bytes")


       parse_dns_response(response, transaction_id)


   except socket.timeout:
       print("\nERROR: DNS request timed out.")


   except OSError as e:
       print(f"\nNetwork error: {e}")

   except (ValueError, struct.error, UnicodeDecodeError) as e:
       print(f"\nInvalid/malformed DNS response: {e}")

   finally:
       sock.close()

def main():
   print("====================================")
   print("      DNS Query Resolver - UDP")
   print("====================================")

   while True:
       dns_server = input(
           "\nEnter DNS server IPv4 address (e.g. 8.8.8.8): "
       ).strip()

       try:
           ipaddress.IPv4Address(dns_server)
           break
       except ipaddress.AddressValueError:
           print("Invalid IPv4 address. Please try again.")

   while True:
       domain = input(
           "\nEnter domain name (or 'exit' to quit): "
       ).strip().lower()

       if domain == "exit":
           print("Program terminated.")
           break

       if not validate_domain(domain):
           print("Invalid domain name. Please try again.")
           continue

       query_dns(domain, dns_server)

if __name__ == "__main__":
   main()
