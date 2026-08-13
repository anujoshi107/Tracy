## Create a Docker image for the React/Vite frontend, install its Node dependencies, 
# copy the frontend code, and when the container starts, run the Vite development server on port 5173.

FROM node:20

WORKDIR /app

COPY package*.json ./

RUN npm install

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host"]